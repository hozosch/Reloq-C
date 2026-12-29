/* Shared phrase pitch planning. Frequency, range and time accumulate in
 * ten-thousandths. Only the rule inputs use whole tenths of Hz or ms. */
#include "reloq61_contour.h"
#include "reloq61_scalar_state.h"
#include "delta_rules_c.h"

static int32_t contour_cell(const unsigned char *fields,unsigned offset)
{
    int32_t result;
    memcpy(&result,fields+offset,sizeof result);
    return result;
}

static void set_contour_cell(unsigned char *fields,unsigned offset,int32_t value)
{
    memcpy(fields+offset,&value,sizeof value);
}

static int read_short(delta_state *d,int32_t ref,int16_t *value)
{
    delta_loc input={0};
    if(!ref||get_parm(d,&input,EVV_AT(delta_loc *,ref),DK_SHORT2))return 0;
    *value=input.field;
    return 1;
}

/* A constant log-frequency increment goes from the initial level to the
 * requested endpoint over the whole phrase. The endpoint must be at
 * least 1 Hz. Keep the ratio rounded before taking its logarithm. */
int32_t reloq61_contour_step(void *state,int32_t length,int32_t initial,
                            int32_t direction,int32_t magnitude,int32_t output)
{
    delta_state *d=state;
    if(!reloq_scalar_begin(d))return 94;
    int16_t steps,level,sign,amount;
    if(!output||!read_short(d,length,&steps)||!read_short(d,initial,&level)||
       !read_short(d,direction,&sign)||!read_short(d,magnitude,&amount)||!level)
        return reloq_scalar_finish(d,94);
    int target=level+sign*amount;
    if(target<10)target=10;
    int32_t ratio=delta_muldiv(level,DELTA_FIXED_ONE,target,1);
    EVV_AT(delta_loc *,output)->value=delta_muldiv(fixed_log(d,ratio),1,steps,1);
    return reloq_scalar_finish(d,0);
}

/* Widen the current accent window geometrically. The baseline is highest
 * at level five and drops one percent per step on either side. */
int32_t reloq61_contour_window(void *state,const struct reloq61_contour_layout *layout,
                              int32_t strength)
{
    delta_state *d=state;
    if(!reloq_scalar_begin(d))return 94;
    int16_t level;
    if(!read_short(d,strength,&level)||level<0)return reloq_scalar_finish(d,94);
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    if(contour_cell(fields,layout->initial_extent)) {
        int32_t extent=contour_cell(fields,layout->extent);
        int32_t baseline=contour_cell(fields,layout->baseline);
        int32_t decay=fixed_pow(d,8600,delta_int_fixed(level));
        int32_t inverse=delta_muldiv(DELTA_FIXED_ONE,DELTA_FIXED_ONE,decay,1);
        int distance=level<5?5-level:level-5;
        set_contour_cell(fields,layout->extent,
            delta_muldiv(extent,delta_muldiv(inverse,1,2,1),DELTA_FIXED_ONE,1));
        set_contour_cell(fields,layout->baseline,delta_muldiv(baseline,100-distance,100,1));
    }
    return reloq_scalar_finish(d,0);
}

/* Measure the phoneme track from the phrase origin. Duration evaluation
 * can backtrack. Scope the two cursors and restore the caller on all exits.
 * A rejected position is still visible to the caller's question policy. */
int32_t reloq61_contour_position(void *state,const struct reloq61_contour_layout *layout,
                                int32_t boundary,int32_t adjustment)
{
    delta_state *d=state;
    if(!d||!d->vars||!boundary||!adjustment||deltaErrorThrown(d))return 94;
    struct measurement {
        delta_rule_block scope;
        delta_loc end,elapsed;
    } *m=evv_frame_push(sizeof *m);
    if(!m)return 94;
    memset(m,0,sizeof *m);
    volatile int entered=0,status=94;
    if(EVV_LAND_SAVE((intptr_t)m->scope.landing))goto done;
    if(ventproc(d,&m->scope.rec,m->scope.fence[0],m->scope.fence[1],
                m->scope.fence[2],m->scope.landing))goto done;
    entered=1;
    int16_t offset;
    if(get_parm(d,&m->end,EVV_AT(delta_loc *,boundary),DK_SYNC)||
       !read_short(d,adjustment,&offset))goto done;
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    const delta_token start={DK_SYNC,contour_cell(fields,248)};
    const delta_token end={DK_SYNC,m->end.value};
    fence(d,0,NULL);
    lpta_rpta_loadp(d,&start,&end);
    m->elapsed.kind=DK_SHORT2;
    dur_expr(d,8,&m->elapsed);
    int32_t last=contour_cell(fields,layout->last_time);
    int32_t position=(int32_t)((uint32_t)contour_cell(fields,layout->origin)+
        (uint32_t)delta_int_fixed(m->elapsed.field+offset));
    set_contour_cell(fields,layout->next_time,position);
    if(position>last||(!position&&!last))status=0;
done:
    if(entered&&vretproc(d,status?94:1))status=94;
    evv_land_forget((uintptr_t)m,(uintptr_t)m+sizeof *m);
    evv_frame_pop(m);
    return status;
}
