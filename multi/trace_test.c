#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
struct task { unsigned int tgid; } task, *current=&task;
#define DEFINE_SPINLOCK(x) int x
#define spin_lock_irqsave(lock,f) do { assert(!(*(lock))); *(lock)=1; f=1; } while(0)
#define spin_unlock_irqrestore(lock,f) do {assert((*(lock)) && (f)); *(lock)=0;} while(0)
#define module_param(...)
#define module_param_array(...)
#define module_param_array_named(...)
#define READ_ONCE(x) (x)
#include "multi.h"
typedef unsigned int gfp_t;
struct vm_area_struct {int unused;};
typedef struct {unsigned long val;} swp_entry_t;
#define swp_offset(x) ((x).val)
#define swp_type(x) 0
#define swp_entry(t,o) ((swp_entry_t){o})
struct page {int speculative;} pages[256];
static int reads;
#define read_swap_cache_async(e,m,v,a) (&pages[(e).val])
static struct page *try_read(swp_entry_t e,bool *allocated,int who){
    assert(e.val && e.val<256 && !multi_lock);
    *allocated=false;
    if (!pages[e.val].speculative) {
        if (!multi_reserve(who,e.val)) return NULL;
        *allocated=true;
    }
    return pages+e.val;
}
#define multi_async(e,m,v,a,b,w) try_read(e,b,w)
#define SetPageReadahead(p) ((p)->speculative=1)
#define swap_readpage(p) (++reads)
#define page_cache_release(p) ((void)(p))
#include "prefetch.inc"
int main(void){
    int i;
    pages_budget=4; mem_pct=75; mem_pid=5; redis_pid=6;
    assert(multi_app()==-1);
    for(i=1;i<=9;i++){
        task.tgid=5;
        assert(multi_read(swp_entry(0,i),0,NULL,0,multi_app())==pages+i);
        task.tgid=6;
        assert(multi_read(swp_entry(0,200-i),0,NULL,0,multi_app())==pages+200-i);
    }
    assert(mp.used[0]==3 && mp.used[1]==1 && reads==4);
    assert(pages[10].speculative && pages[12].speculative && pages[190].speculative);
    assert(!pages[13].speculative && !pages[189].speculative);
    multi_drop(10,1);
    multi_drop(190,0);
    assert(mp.used[0]==2 && mp.used[1]==0 && mp.consumed[0]==1 && mp.expired[1]==1);
    pages_budget=0;
    assert(multi_read(swp_entry(0,13),0,NULL,0,0)==pages+13 && reads==4);
    puts("PASS: interleaved forward/reverse misses, 3:1 cap, consumption, eviction, demand-only");
    return 0;
}
