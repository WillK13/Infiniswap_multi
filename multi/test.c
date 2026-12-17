#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "policy.h"

static struct policy p;
int main(void)
{
    int i, j;
    unsigned int pct[] = {0, 25, 50, 75, 100, 101};
    long a = 0, b = 0;
    for (i = 0; i <= 40; i++) {
        a = observe(&p.history[0], 0, 5 + 2*i);
        b = observe(&p.history[1], 0, 200 - 3*i);
    }
    assert(a == 2 && b == -3);
    assert(!observe(&p.history[0], 1, 1));
    for (i = 0; i < 6; i++) {
        unsigned int limit = pct[i] == 101 ? 100 : pct[i];
        memset(&p, 0, sizeof p);
        for (j = 1; j <= 100; j++) {
            assert(admit(&p, 0, j, 100, pct[i]) == (j <= (int)limit));
            assert(!admit(&p, 0, j, 100, pct[i]));
        }
        for (j = 101; j <= 200; j++)
            admit(&p, 1, j, 100, pct[i]);
        assert(p.used[0] == limit && p.used[1] == 100 - limit);
        printf("pct=%u slots=%u/%u\n", pct[i], p.used[0], p.used[1]);
        for (j = 1; j <= 200; j++) {
            retire(&p, j, 1);
            retire(&p, j, 0);
        }
        assert(!p.used[0] && !p.used[1]);
        assert(p.consumed[0] + p.consumed[1] == 100);
        assert(!p.expired[0] && !p.expired[1]);
    }
    assert(!admit(&p, 0, 1, 0, 101));
    assert(admit(&p, 0, 1, 1, 101));
    retire(&p, 1, 0);
    assert(admit(&p, 1, 1, 1, 101));
    assert(p.expired[0] == 1);
    return 0;
}
