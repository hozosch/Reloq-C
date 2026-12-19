/* SPDX-License-Identifier: GPL-3.0-or-later
 * Recognize an ASCII digit run before the language grammar consumes it.
 * Never parse the value into a machine integer: leading zeros and very long
 * identifiers must survive, and offsets belong to the original UTF-8 bytes.
 */
#ifndef RELOQ_NUMBER_READING_H
#define RELOQ_NUMBER_READING_H
#include <stddef.h>
#include <string.h>

static int nr_digit(unsigned char c) { return c>='0' && c<='9'; }
static int nr_letter(unsigned char c)
{ return (c>='a'&&c<='z')||(c>='A'&&c<='Z'); }

static size_t nr_space(const unsigned char *s,size_t n)
{
    if(n && (*s==' '||*s=='\t'))return 1;
    if(n>=2 && s[0]==0xc2 && s[1]==0xa0)return 2;
    if(n>=3 && s[0]==0xe2 && s[1]==0x80 && s[2]==0xaf)return 3;
    return 0;
}
static size_t nr_left(const unsigned char *s,size_t p)
{
    while(p) {
        if(s[p-1]==' '||s[p-1]=='\t')--p;
        else if(p>=2 && nr_space(s+p-2,2)==2)p-=2;
        else if(p>=3 && nr_space(s+p-3,3)==3)p-=3;
        else break;
    }
    return p;
}
static size_t nr_right(const unsigned char *s,size_t n,size_t p)
{
    size_t z;
    while((z=nr_space(s+p,n-p)))p+=z;
    return p;
}

/* Case-fold ASCII only. Other scripts are matched literally. */
static int nr_matches(const unsigned char *s,size_t n,size_t p,int before,const char *list)
{
    while(*list) {
        const char *q=strchr(list,'|');
        size_t len=q?(size_t)(q-list):strlen(list);
        if(len && len<=(before?p:n-p)) {
            size_t start=before?p-len:p,i=0;
            for(;i<len;++i) {
                unsigned char c=s[start+i];
                if(c>='A'&&c<='Z')c+='a'-'A';
                if(c!=(unsigned char)list[i])break;
            }
            if(i==len && !(before && start && nr_letter(s[start]) && nr_letter(s[start-1]))
               && !(!before && start+len<n && nr_letter(s[start+len-1]) && nr_letter(s[start+len])))
                return 1;
        }
        if(!q)break;
        list=q+1;
    }
    return 0;
}
static const char *nr_labels(int family)
{
    switch(family) {
    case 2:return "teléfono|móvil|número de pedido|número de cuenta|código de verificación|código postal";
    case 3:return "téléphone|numéro de commande|numéro de compte|code de vérification|code postal";
    case 4:return "telefon|telefonnummer|tel.|mobilnummer|handynummer|bestellnummer|auftragsnummer|kundennummer|kontonummer|kartennummer|sendungsnummer|bestätigungscode|prüfcode|postleitzahl|plz";
    case 5:return "telefono|cellulare|numero d'ordine|numero di conto|codice di verifica|cap";
    case 6:return "手机号|手机号码|手機號碼|电话号码|電話號碼|联系电话|订单号|訂單號|快递单号|运单号|单号|编号|账号|帳號|卡号|验证码|驗證碼|qq号|qq群号|群号";
    case 7:return "telefone|celular|número do pedido|número da conta|código de verificação|cep";
    case 8:return "電話番号|注文番号|口座番号|認証コード|郵便番号";
    case 9:return "puhelin|puhelinnumero|tilausnumero|tilinumero|vahvistuskoodi|postinumero";
    case 10:return "전화번호|주문번호|계좌번호|인증번호|우편번호";
    case 18:return "τηλέφωνο|αριθμός παραγγελίας|κωδικός επαλήθευσης";
    case 19:return "telefono|numero de pedido|codigo postal";
    case 20:return "telèfon|número de comanda|número de compte|codi de verificació|codi postal";
    default:return "";
    }
}
static int nr_label(const unsigned char *s,size_t n,size_t a,size_t b,int family)
{
    static const char common[]="id|pin|otp|iban|phone number|mobile number|telephone number|qq number|group number|tracking number|tracking code|order number|account number|card number|verification code|confirmation code|zip code|postal code";
    if(a && strchr(":=#-",s[a-1]))a=nr_left(s,a-1);
    else if(a>=3 && !memcmp(s+a-3,"：",3))a=nr_left(s,a-3);
    const char *labels=nr_labels(family);
    return nr_matches(s,n,a,1,labels)||nr_matches(s,n,a,1,common)||
           nr_matches(s,n,b,0,labels)||nr_matches(s,n,b,0,common);
}
static int nr_compact_date(const unsigned char *s)
{
    int year=(s[0]-'0')*10+s[1]-'0', month=(s[4]-'0')*10+s[5]-'0', day=(s[6]-'0')*10+s[7]-'0';
    return year>=19 && year<=21 && month>=1 && month<=12 && day>=1 && day<=31;
}
struct nr_run { size_t end; int split, phone; };
static struct nr_run nr_read(const unsigned char *s,size_t n,size_t start,
    const unsigned char *modes,int language,int mode,int threshold)
{
    int family=language>>16;
    int comma=family==1||language==0x20001||family==6||family==8||family==10;
    unsigned char grouping=comma?',':'.';
    size_t end=start;
    while(end<n && nr_digit(s[end]))++end;
    size_t digits=end-start;
    if(mode==1 && digits<=3 && s[start]!='0') {
        while(end<n) {
            size_t sep=s[end]==grouping?1:nr_space(s+end,n-end);
            size_t p=end+sep;
            if(!sep||n-p<3||!nr_digit(s[p])||!nr_digit(s[p+1])||!nr_digit(s[p+2])||
               (p+3<n&&nr_digit(s[p+3])))break;
            end=p+3;digits+=3;
        }
    }
    struct nr_run run={end,0,0};
    if(mode==1 && digits<(size_t)threshold)return run;
    if(modes)for(size_t i=start;i<end;++i)if(modes[i])return run;
    /* Leave dates, times, decimals, versions, fractions and ranges intact,
     * including the last part when scanning resumes after a separator. */
    if((start>=2 && strchr(".,:/-",s[start-1]) && nr_digit(s[start-2]))||
       (end+1<n && strchr(".,:/-",s[end]) && nr_digit(s[end+1])))return run;
    if(end<n && ((end+3<=n && (!memcmp(s+end,"\xef\xb8\x8f",3)||!memcmp(s+end,"\xe2\x83\xa3",3)))))return run;
    size_t a=nr_left(s,start),b=nr_right(s,n,end);
    static const char money[]="$|€|£|¥|₩|₹|₽|eur|usd|gbp|cad|aud|brl|jpy|chf|cny|krw|euro|euros|dollar|dollars|pounds|yen|元|円|원|%";
    if(nr_matches(s,n,a,1,money)||nr_matches(s,n,b,0,money))return run;
    int label=nr_label(s,n,a,b,family);
    if(!label && ((start && nr_letter(s[start-1]))||(end<n && nr_letter(s[end]))))return run;
    if(!label && end-start==8 && nr_compact_date(s+start))return run;
    run.phone=family==6 && end-start==11 && s[start]=='1' && s[start+1]>='3' && s[start+1]<='9';
    run.split=mode==1 || label || run.phone ||
        (a && s[a-1]=='+' && digits>=7 && digits<=15 && (a==1||!nr_digit(s[a-2])));
    return run;
}
#endif
