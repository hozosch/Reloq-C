/* Adapt ReLoq's public voice controls to the internal ECI voice slots.
 * The renderer uses formant synthesis for every registered dialect. */
#include <stdint.h>
#include <string.h>
#include "evv_abi.h"
#include "reloq61_catalog.h"
#include "reloq61_family_count.h"
#include "reloq_inline_tags.h"
#include "reloq_eci.h"

extern char standardVoices[];
extern void setRealWorldParamsFromECIParams(char *voice,int32_t which);

enum {
    DIALECTS=2, SLOTS=16, RECORD_SIZE=80, HEADER_SIZE=4,
    PARAMETER_OFFSET=32, PRESENT_OFFSET=64,
    BANK_SIZE=HEADER_SIZE+SLOTS*RECORD_SIZE,
    TABLE_SIZE=RELOQ61_ECI_FAMILIES*DIALECTS*BANK_SIZE,
    CONCATENATIVE_SIZE=RELOQ61_ECI_FAMILIES*DIALECTS*3*BANK_SIZE,
    ALL_PARAMS=-1
};

/* Only changed controls are sent to the language on the first request.
 * These are the neutral points observed at the ECI phoneme interface in
 * dev25. They affect the initial comparison only, never the public presets. */
static void controller_baseline(struct reloq_inline_word *v,int32_t id)
{
    v->volume=92;
    switch(id) {
    case RELOQ_ECI_FRENCH_FRANCE:
    case RELOQ_ECI_CHINESE_CHINA:
    case RELOQ_ECI_CHINESE_TAIWAN:
        v->pitch=69;
        break;
    case RELOQ_ECI_JAPANESE:
        v->pitch=74;
        v->inflection=35;
        break;
    }
}

static void initialize_bank(char *bank,int32_t id)
{
    static const char *const names[]={
        "Adult Male 1","Adult Female 1","Child 1","Adult Male 2",
        "Adult Male 3","Adult Female 2","Elderly Female 1","Elderly Male 1"
    };
    const int32_t present=1;
    memcpy(bank,&present,sizeof present);
    for(unsigned i=0;i<sizeof names/sizeof *names;++i) {
        char *record=bank+HEADER_SIZE+i*RECORD_SIZE;
        struct reloq_inline_word v={0};
        reloq_inline_preset(&v,(int)i+1);
        if(i==0)controller_baseline(&v,id);
        const int32_t params[]={v.gender,v.head_size,v.pitch,v.inflection,
            v.roughness,v.breathiness,v.speed,v.volume};
        memcpy(record,names[i],strlen(names[i])+1);
        memcpy(record+PARAMETER_OFFSET,params,sizeof params);
        setRealWorldParamsFromECIParams(record,ALL_PARAMS);
        memcpy(record+PRESENT_OFFSET,&present,sizeof present);
    }
}

THIS void *isv_ctor(void *self)
{
    memset(standardVoices,0,TABLE_SIZE);
    for(const struct reloq61_locale *p=reloq61_locales;p->id;++p) {
        unsigned family=(unsigned)p->id>>16,dialect=p->id&255;
        if(!family||family>RELOQ61_ECI_FAMILIES||dialect>=DIALECTS)continue;
        initialize_bank(standardVoices+((family-1)*DIALECTS+dialect)*BANK_SIZE,p->id);
    }
    return self;
}

THIS void *scv_ctor(char *table)
{
    memset(table,0,CONCATENATIVE_SIZE);
    return table;
}

ALIAS("??0InitializeStandardVoices@@QAE@XZ", "isv_ctor");
ALIAS("??0StandardConcatenativeVoices@@QAE@XZ", "scv_ctor");
