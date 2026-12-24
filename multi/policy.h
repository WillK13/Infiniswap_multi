/* Called under one lock. Units are speculative swap pages, never bytes. */
#define MULTI_SLOTS 65536
struct stream {
    long delta[32];
    unsigned long last;
    unsigned int type, n, next, valid;
};
struct ticket {
    unsigned long key;
    unsigned int owner; /* 0 empty, 1 memcached, 2 redis */
};
struct policy {
    struct stream history[2];
    struct ticket slots[MULTI_SLOTS];
    unsigned int used[2], issued[2], denied[2], consumed[2], expired[2];
};

static long observe(struct stream *s, unsigned int type, unsigned long offset)
{
    int width, i, votes;
    long candidate = 0, d;
    if (!s->valid || type != s->type) {
        s->type = type;
        s->last = offset;
        s->valid = 1;
        s->next = s->n = 0;
        return 0;
    }
    d = (long)offset - (long)s->last;
    s->last = offset;
    if (!d)
        return 0;
    s->delta[s->next] = d;
    s->next = (s->next + 1) & 31;
    if (s->n < 32)
        s->n++;
    for (width = 8; width <= (int)s->n; width *= 2) {
        votes = 0;
        for (i = 1; i <= width; i++) {
            d = s->delta[(s->next - i) & 31];
            if (!votes)
                candidate = d;
            votes += d == candidate ? 1 : -1;
        }
        votes = 0;
        for (i = 1; i <= width; i++)
            votes += s->delta[(s->next - i) & 31] == candidate;
        if (votes > width / 2)
            return candidate;
    }
    return 0;
}

/* Direct mapped. A collision can suppress speculation, never replace a ticket. */
static struct ticket *ticket_for(struct policy *p, unsigned long key)
{
    return &p->slots[(key * 11400714819323198485ULL) >> 48];
}

static int admit(struct policy *p, unsigned int who, unsigned long key,
                 unsigned int total, unsigned int pct)
{
    struct ticket *t = ticket_for(p, key);
    unsigned int a = total * pct / 100;
    if (total > MULTI_SLOTS || t->owner ||
        p->used[0] + p->used[1] >= total ||
        (pct <= 100 && p->used[who] >= (who ? total - a : a))) {
        p->denied[who]++;
        return 0;
    }
    t->owner = who + 1;
    t->key = key;
    p->used[who]++;
    return 1;
}

static void retire(struct policy *p, unsigned long key, int hit)
{
    struct ticket *t = ticket_for(p, key);
    unsigned int who;
    if (!t->owner || t->key != key)
        return;
    who = t->owner - 1;
    t->owner = 0;
    p->used[who]--;
    if (hit)
        p->consumed[who]++;
    else
        p->expired[who]++;
}
