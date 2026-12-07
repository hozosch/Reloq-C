#ifndef RELOQ_STATE_NAMES_H
#define RELOQ_STATE_NAMES_H

/* US postal codes only; used after the shared address context has already
 * distinguished locations from ordinary two-letter words and acronyms. */
static inline const char *reloq_state_name(const unsigned char *code)
{
    static const struct {char code[3];const char *name;} states[]={
        {"AL","Alabama"},{"AK","Alaska"},{"AZ","Arizona"},{"AR","Arkansas"},
        {"CA","California"},{"CO","Colorado"},{"CT","Connecticut"},{"DE","Delaware"},
        {"FL","Florida"},{"GA","Georgia"},{"HI","Hawaii"},{"ID","Idaho"},
        {"IL","Illinois"},{"IN","Indiana"},{"IA","Iowa"},{"KS","Kansas"},
        {"KY","Kentucky"},{"LA","Louisiana"},{"ME","Maine"},{"MD","Maryland"},
        {"MA","Massachusetts"},{"MI","Michigan"},{"MN","Minnesota"},{"MS","Mississippi"},
        {"MO","Missouri"},{"MT","Montana"},{"NE","Nebraska"},{"NV","Nevada"},
        {"NH","New Hampshire"},{"NJ","New Jersey"},{"NM","New Mexico"},{"NY","New York"},
        {"NC","North Carolina"},{"ND","North Dakota"},{"OH","Ohio"},{"OK","Oklahoma"},
        {"OR","Oregon"},{"PA","Pennsylvania"},{"RI","Rhode Island"},{"SC","South Carolina"},
        {"SD","South Dakota"},{"TN","Tennessee"},{"TX","Texas"},{"UT","Utah"},
        {"VT","Vermont"},{"VA","Virginia"},{"WA","Washington"},{"WV","West Virginia"},
        {"WI","Wisconsin"},{"WY","Wyoming"},
    };
    if(!code)return 0;
    for(unsigned i=0;i<sizeof states/sizeof *states;++i)
        if(code[0]==(unsigned char)states[i].code[0]&&code[1]==(unsigned char)states[i].code[1])return states[i].name;
    return 0;
}
#endif
