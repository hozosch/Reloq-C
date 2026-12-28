/* Keep a caller's scan and speculative tests outside the acoustic pass. */
#ifndef RELOQ61_ACOUSTIC_CURSOR_H
#define RELOQ61_ACOUSTIC_CURSOR_H
#include "reloq61_scalar_state.h"
struct cursor {
    delta_tpos left,right;
    unsigned char scan[8];
    int8_t compared,fences,testing;
};
static inline struct cursor save_cursor(delta_state *d)
{
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    struct cursor saved={.left=d->lpta,.right=d->rpta,
        .compared=v->compared_equal,.fences=v->fence_count,.testing=v->testing};
    memcpy(saved.scan,&v->scan_ptr,8);v->fence_count=0;v->testing=0;
    return saved;
}
static inline int32_t finish(delta_state *d,const struct cursor *saved,int32_t status)
{
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    d->lpta=saved->left;d->rpta=saved->right;
    memcpy(&v->scan_ptr,saved->scan,8);v->compared_equal=saved->compared;
    v->fence_count=saved->fences;v->testing=saved->testing;
    return reloq_scalar_finish(d,status);
}
#endif
