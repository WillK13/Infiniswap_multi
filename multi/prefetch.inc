/* The demanded page always goes first and is never subject to a quota. */
static struct page *multi_read(swp_entry_t entry, gfp_t mask,
                               struct vm_area_struct *vma, unsigned long addr,
                               int who)
{
    struct page *demand, *page;
    bool allocated;
    unsigned long flags, off = swp_offset(entry);
    long stride;
    int i;
    swp_entry_t next;

    demand = read_swap_cache_async(entry, mask, vma, addr);
    if (!demand)
        return NULL;
    multi_drop(entry.val, 1);
    spin_lock_irqsave(&multi_lock, flags);
    faults[who]++;
    stride = observe(&mp.history[who], swp_type(entry), off);
    spin_unlock_irqrestore(&multi_lock, flags);
    if (!stride || !READ_ONCE(pages_budget))
        return demand;
    for (i = 0; i < 4; i++) {
        if ((stride < 0 && off <= -stride) ||
            (stride > 0 && off > ~0UL - stride))
            break;
        off += stride;
        next = swp_entry(swp_type(entry), off);
        if (swp_offset(next) != off)
            break;
        page = multi_async(next, mask, vma, addr, &allocated, who);
        if (!page)
            break;
        if (allocated) {
            spin_lock_irqsave(&multi_lock, flags);
            mp.issued[who]++;
            spin_unlock_irqrestore(&multi_lock, flags);
            SetPageReadahead(page);
            swap_readpage(page);
        }
        page_cache_release(page);
    }
    return demand;
}
