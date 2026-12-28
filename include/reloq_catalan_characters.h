#ifndef RELOQ_CATALAN_CHARACTERS_H
#define RELOQ_CATALAN_CHARACTERS_H
#include <stddef.h>
#include <stdint.h>

/* The Catalan word planner, native character rule and Unicode layer
 * share this inventory. Keys are Unicode scalars, values use the native
 * Central Catalan input encoding (Windows-1252). */
static inline const char *reloq_ca_character_name(uint32_t c)
{
    static const char *const names[]={
        "a","b\351","c\351","d\351","\351","efa","g\351","hac","i","jota",
        "ca","ela","ema","ena","o","pe","cu","erra","essa","te","u","ve baixa",
        "ve doble","ics","i grega","zeta"};
    static const char *const digits[]={
        "zero","u","dos","tres","quatre","cinc","sis","set","vuit","nou"};
    if((c>='A'&&c<='Z')||(c>=192&&c<=222&&c!=215))c+=32;
    if(c>='a'&&c<='z')return names[c-'a'];
    if(c>='0'&&c<='9')return digits[c-'0'];
    switch(c) {
    case 224:return "\340 amb accent greu";
    case 232:return "\350 amb accent greu";
    case 233:return "\351 amb accent agut";
    case 237:return "i amb accent agut";
    case 239:return "i amb di\350resi";
    case 242:return "\362 amb accent greu";
    case 243:return "\363 amb accent agut";
    case 250:return "u amb accent agut";
    case 252:return "u amb di\350resi";
    case 225:return "a amb accent agut";
    case 241:return "ena amb titlla";
    case 231:return "ce trencada";
    case 183:return "punt volat";
    case 9:return "tabulador";
    case 10:case 13:return "salt de l\355nia";
    case 96:return "accent greu";
    case '$':return "d\362lar";
    case '<':return "menor que";
    case '>':return "major que";
    case '[':return "obre claud\340tor";
    case ']':return "tanca claud\340tor";
    case '{':return "obre clau";
    case '}':return "tanca clau";
    case '|':return "barra vertical";
    case '^':return "accent circumflex";
    case '~':return "titlla";
    case '.':return "punt";
    case ',':return "coma";
    case ':':return "dos punts";
    case ';':return "punt i coma";
    case '?':return "interrogant";
    case '!':return "exclamaci\363";
    case '-':return "guionet";
    case ' ':return "espai";
    case '\'':case 0x2019:return "ap\362strof";
    case '"':return "cometes";
    case '@':return "arrova";
    case 0x20ac:return "euro";
    case '%':return "per cent";
    case '&':return "i comercial";
    case '/':return "barra";
    case '\\':return "barra inversa";
    case '#':return "coixinet";
    case '+':return "m\351s";
    case '=':return "igual";
    case '*':return "asterisc";
    case '_':return "gui\363 baix";
    case '(':return "obre par\350ntesi";
    case ')':return "tanca par\350ntesi";
    case 0xe2:return "a amb accent circumflex";
    case 0xe3:return "a amb titlla";
    case 0xe4:return "a amb di\350resi";
    case 0xe5:return "a amb anell";
    case 0xe6:return "lligadura a e";
    case 0xea:return "e amb accent circumflex";
    case 0xeb:return "e amb di\350resi";
    case 0xec:return "i amb accent greu";
    case 0xee:return "i amb accent circumflex";
    case 0xf0:return "ed";
    case 0xf4:return "o amb accent circumflex";
    case 0xf5:return "o amb titlla";
    case 0xf6:return "o amb di\350resi";
    case 0xf8:return "o barrada";
    case 0xf9:return "u amb accent greu";
    case 0xfb:return "u amb accent circumflex";
    case 0xfd:return "i grega amb accent agut";
    case 0xfe:return "thorn";
    case 0xdf:return "essa doble alemanya";
    case 0xff:case 0x178:return "i grega amb di\350resi";
    case 0x152:case 0x153:return "lligadura o e";
    case 0x160:case 0x161:return "essa amb h\340txec";
    case 0x17d:case 0x17e:return "zeta amb h\340txec";
    case 0xab:return "obre cometes baixes";
    case 0xbb:return "tanca cometes baixes";
    case 0x201c:return "obre cometes altes";
    case 0x201d:return "tanca cometes altes";
    case 0x2018:return "obre cometa simple";
    case 0x2026:return "punts suspensius";
    case 0x2014:return "gui\363 llarg";
    case 0x2013:return "gui\363 mitj\340";
    case 0xa1:return "obre exclamaci\363";
    case 0xbf:return "obre interrogant";
    case 0xa0:return "espai inseparable";
    case 0x192:return "efa amb ganxo";
    case 0x2c6:return "accent circumflex";
    case 0x2dc:return "titlla";
    case 0x2039:return "obre cometa angular";
    case 0x203a:return "tanca cometa angular";
    case 0xa6:return "barra vertical trencada";
    case 0xaa:return "ordinal femen\355";
    case 0xad:return "guionet opcional";
    case 0xaf:return "m\340cron";
    case 0xb8:return "trencat";
    case 0xba:return "ordinal mascul\355";
    case 0xbc:return "un quart";
    case 0xbd:return "un mig";
    case 0xbe:return "tres quarts";
    case 0x201a:return "cometa baixa dreta";
    case 0x201e:return "cometa doble baixa dreta";
    case 0x2020:return "signe d\222obelisc";
    case 0x2021:return "signe d\222obelisc de dos bra\347os";
    case 0x2030:return "per mil";
    case 0x2022:return "punt de llista";
    case 0x2122:return "marca comercial";
    case 0xa2:return "centau";
    case 0xa3:return "lliura";
    case 0xa4:return "moneda desconeguda";
    case 0xa5:return "ien";
    case 0xa7:return "secci\363";
    case 0xa8:return "di\350resi";
    case 0xa9:return "drets d\222autor";
    case 0xac:return "negaci\363";
    case 0xae:return "marca registrada";
    case 0xb0:return "grau";
    case 0xb1:return "signe de m\351s o menys";
    case 0xb2:return "super\355ndex dos";
    case 0xb3:return "super\355ndex tres";
    case 0xb4:return "accent agut";
    case 0xb5:return "mi";
    case 0xb6:return "marca de par\340graf";
    case 0xb9:return "super\355ndex u";
    case 0xd7:return "signe de multiplicaci\363";
    case 0xf7:return "signe de divisi\363";
    default:return NULL;
    }
}

#endif
