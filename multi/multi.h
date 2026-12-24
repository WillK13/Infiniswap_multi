#include <linux/moduleparam.h>
#include <linux/sched.h>
#include "policy.h"

static DEFINE_SPINLOCK(multi_lock);
static struct policy mp;
static unsigned int mem_pid, redis_pid, pages_budget = 4096, mem_pct = 101;
static unsigned int faults[2];
module_param(mem_pid, uint, 0600);
module_param(redis_pid, uint, 0600);
module_param(pages_budget, uint, 0600);
module_param(mem_pct, uint, 0600);
module_param_array(faults, uint, NULL, 0400);
#define MULTI_STAT(field) module_param_array_named(field, mp.field, uint, NULL, 0400)
MULTI_STAT(used);
MULTI_STAT(issued);
MULTI_STAT(denied);
MULTI_STAT(consumed);
MULTI_STAT(expired);

static int multi_app(void)
{
    unsigned int id = current->tgid;
    if (id && id == READ_ONCE(mem_pid))
        return 0;
    if (id && id == READ_ONCE(redis_pid))
        return 1;
    return -1;
}

static void multi_drop(unsigned long key, int hit)
{
    unsigned long flags;
    spin_lock_irqsave(&multi_lock, flags);
    retire(&mp, key, hit);
    spin_unlock_irqrestore(&multi_lock, flags);
}

static int multi_reserve(int who, unsigned long key)
{
    unsigned long flags;
    int ok;
    spin_lock_irqsave(&multi_lock, flags);
    ok = admit(&mp, who, key, READ_ONCE(pages_budget), READ_ONCE(mem_pct));
    spin_unlock_irqrestore(&multi_lock, flags);
    return ok;
}
