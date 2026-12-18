/* CutBrio CPU effect fields. Each worker owns a disjoint band of destination rows.
   Coordinates are pixel centres. All inputs are immutable straight-alpha RGBA. */
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define API __declspec(dllexport)
#define TAU 6.28318530718f
typedef unsigned char byte;
typedef struct {byte c[4];} Pixel;

static inline float clamp(float a,float b,float c){return a<b?b:a>c?c:a;}
static inline float sat(float a){return clamp(a,0,1);}
static inline byte quant(float x){return (byte)(clamp(x,0,255)+.5f);}
static inline float lerp(float a,float b,float t){return a+(b-a)*t;}
static inline float frac(float a){return a-floorf(a);}
static inline float smooth(float v){v=sat(v);return v*v*(3-2*v);}
static inline float sq(float a){return a*a;}
static inline float luma(Pixel p){return .2126f*p.c[0]+.7152f*p.c[1]+.0722f*p.c[2];}
static inline Pixel mix(Pixel a,Pixel b,float t){
    if(t<=0)return a;
    if(t>=1)return b;
    float u=(1-t)*a.c[3],v=t*b.c[3],z=u+v;
    if(z==0)return (Pixel){{0}};
    for(int c=0;c<3;c++)a.c[c]=quant((a.c[c]*u+b.c[c]*v)/z);
    a.c[3]=quant(z);
    return a;
}
static inline Pixel sample(const Pixel *p,int w,int h,float x,float y){
    x=clamp(x,0,w-1);y=clamp(y,0,h-1);
    int i=(int)x,j=(int)y,ix=i+(i<w-1),jy=j+(j<h-1);
    x-=i;y-=j;
    Pixel a=p[j*w+i],b=p[j*w+ix],c=p[jy*w+i],d=p[jy*w+ix];
    if((a.c[3]&b.c[3]&c.c[3]&d.c[3])!=255)
        return mix(mix(a,b,x),mix(c,d,x),y);
    for(int k=0;k<3;k++)a.c[k]=quant(lerp(lerp(a.c[k],b.c[k],x),lerp(c.c[k],d.c[k],x),y));
    return a;
}
static inline float random3(int x,int y,int z,unsigned seed){
    unsigned a=x*374761393u+y*668265263u+z*1274126177u+seed*2654435761u;
    a=(a^(a>>13))*1274126177u;
    return ((a^(a>>16))>>8)*(1.f/16777216.f);
}
static float noise(float x,float y,float t,unsigned seed){
    int i=floorf(x),j=floorf(y),k=floorf(t);
    x=smooth(x-i);y=smooth(y-j);t=smooth(t-k);
    float v[2];
    for(int z=0;z<2;z++)
        v[z]=lerp(lerp(random3(i,j,k+z,seed),random3(i+1,j,k+z,seed),x),
                  lerp(random3(i,j+1,k+z,seed),random3(i+1,j+1,k+z,seed),x),y);
    return lerp(v[0],v[1],t);
}
static float clouds(float x,float y,float t,unsigned seed){
    return .56f*noise(x,y,t,seed)+.28f*noise(x*2,y*2,t,seed)+.16f*noise(x*5,y*5,t,seed);
}

/* Signed distance to an alpha boundary, using two directional chamfer sweeps. */
API void ac_distance(const Pixel *p,int w,int h,float *d){
    for(int i=0;i<w*h;i++)d[i]=w+h;
    for(int s=1;s>=-1;s-=2)
      for(int y=s>0?0:h-1;y>=0&&y<h;y+=s)
        for(int x=s>0?0:w-1;x>=0&&x<w;x+=s){
            int i=y*w+x,b=p[i].c[3]>=128;
            for(int k=0;k<4;k++){
                int a=x+(k?k-2:-s),v=y-(k?s:0);
                if(a<0||a>=w||v<0||v>=h){if(b)d[i]=.5f;continue;}
                int j=v*w+a;
                float len=(k==1||k==3)?1.41421356f:1.f;
                d[i]=fminf(d[i],((p[j].c[3]>=128)!=b)?.5f*len:d[j]+len);
            }
        }
    for(int i=0;i<w*h;i++)if(p[i].c[3]>=128)d[i]=-d[i];
}

static Pixel time_sample(const Pixel **series,int count,int i,float u){
    float n=sat(u)*(count-1);
    int a=(int)n;
    return a==count-1?series[a][i]:mix(series[a][i],series[a+1][i],n-a);
}
static Pixel gather(const Pixel *p,int w,int h,int x,int y,int mode,float dx,float dy,float radius){
    if(radius<.25f)return p[y*w+x];
    float accum[3]={0},sum=0,weight=0;
    int n=(mode==53||mode==52)?25:16;
    for(int j=0;j<n;j++){
        float t=(float)j/(n-1),xx=x,yy=y,g=1;
        if(mode==53||mode==52){
            float r=radius*sqrtf(t);
            xx+=r*cosf(j*2.3999632f);yy+=r*sinf(j*2.3999632f);
        }else if(mode==54||mode==45){
            float a=radius*(t-.5f)/fmaxf(sqrtf(dx*dx+dy*dy),.01f);
            xx+=dx*(cosf(a)-1)-dy*sinf(a);yy+=dx*sinf(a)+dy*(cosf(a)-1);
        }else{
            float z=t*radius/fmaxf(.01f,sqrtf(dx*dx+dy*dy));
            xx-=dx*z;yy-=dy*z;
        }
        Pixel s=sample(p,w,h,xx,yy);
        if(mode==71)g=(1-.75f*t)*smooth((luma(s)-125)/105);
        for(int k=0;k<3;k++)accum[k]+=s.c[k]*s.c[3]*g;
        sum+=s.c[3]*g;weight+=g;
    }
    Pixel a=p[y*w+x];
    if(mode==71){
        for(int k=0;k<3;k++)a.c[k]=quant(a.c[k]+accum[k]/(255*n)*1.45f);
    }else if(sum>0){
        for(int k=0;k<3;k++)a.c[k]=quant(accum[k]/sum);
        a.c[3]=quant(sum/weight);
    }else a.c[3]=0;
    return a;
}

API void ac_rows(int mode,int w,int h,int begin,int end,const Pixel *p,const Pixel *q,
                 Pixel *dst,const float *args,const float *dist,const Pixel **frames,int count,int seed){
    float t=args[0],cx=args[1]*w,cy=args[2]*h,str=args[3],phase=args[4],radius=args[5];
    float unit=fminf(w,h),diag=sqrtf(sq(fmaxf(cx,w-cx))+sq(fmaxf(cy,h-cy)));
    Pixel ink={{args[6],args[7],args[8],255}};
    for(int y=begin;y<end;y++)for(int x=0;x<w;x++){
        int i=y*w+x;
        float dx=x-cx,dy=y-cy,d=sqrtf(dx*dx+dy*dy),r=d/unit,u=(x+.5f)/w,v=(y+.5f)/h;
        float X=x,Y=y,m=0,a=0,b=0;
        Pixel out=p[i];
        switch(mode){
        case 25: out=time_sample(frames,count,i,v);break;
        case 38:case 100:case 147:
            a=(d/diag-t)*11;
            b=mode==38?a*expf(-a*a*2):sinf(a*3.3f)*expf(-a*a*.25f);
            b*=unit*.047f*sinf(TAU*.5f*t)/fmaxf(1,d);
            X+=dx*b;Y+=dy*b;
            out=sample(p,w,h,X,Y);
            if(mode==147)out=mix(out,sample(q,w,h,X,Y),smooth(.5f-a*2));
            break;
        case 42:case 43:
            out=gather(p,w,h,x,y,mode,1,mode==42?0:-1,radius*unit);break;
        case 44:case 45:case 51:case 52:case 53:case 54:case 55:case 71:case 27:
            a=mode==53?luma(q[i])/255:mode==52?smooth((r-.15f)*2.6f):
              mode==54?r*r*2:mode==55?smooth((r-.04f)*4)*smooth((.58f-r)*5):r;
            out=gather(p,w,h,x,y,mode,dx,dy,a*radius*unit);break;
        case 60:case 61:case 68:case 69:case 72:case 73:case 75:
            if(mode==60){
                m=expf(-sq((u-.45f*t+.15f+.08f*sinf(v*6+phase))*3))*sinf(t*TAU*.5f);
                ink=(Pixel){{255,110,35,255}};
            }else if(mode==61){
                m=.55f;ink=mix((Pixel){{42,126,255,255}},(Pixel){{255,90,25,255}},u);
            }else if(mode==68)m=expf(-sq((u-1.48f*t+.24f)*7)-sq((v-.7f+.4f*t)*6));
            else if(mode==69)m=expf(-sq((u+v*.44f-t*1.94f+.25f)*16));
            else if(mode==72){
                a=noise(u*5,0,phase,seed);
                m=expf(-sq((v-.22f-a*.34f)*5))*(.2f+.8f*noise(u*64,v,phase,seed));
                ink=mix((Pixel){{140,40,255,255}},(Pixel){{10,255,162,255}},a);
            }else if(mode==73){
                m=.68f*clouds(u*4+phase,v*4,phase*.48f,seed);
                for(int c=0;c<3;c++)out.c[c]=quant(out.c[c]*(1-m));
                break;
            }else{
                float sx=clamp(args[1]+t*.62f-.31f,.04f,.96f),sy=args[2]-.22f;
                float D=sq(u-sx)+sq(v-sy);
                m=.0025f/(D+.0006f)+expf(-fabsf(v-sy)*180-fabsf(u-sx)*5);
                for(int j=1;j<=5;j++){
                    float k=.46f*j,R=sqrtf(sq(u-lerp(sx,.5f,k))+sq(v-lerp(sy,.5f,k)));
                    m+=.28f*expf(-sq((R-.014f*j)*120))+.12f*sat(1-R/(.02f*j));
                }
            }
            for(int c=0;c<3;c++)out.c[c]=quant(out.c[c]+(255-out.c[c])*m*ink.c[c]/255);
            break;
        case 74:case 180:case 199:{
            float z=dist[i]/unit;
            float band=frac(z*25-2*t);
            m=smooth((.155f-fabsf(band-.5f))*14)*sat(1-z*7)*sat(z*unit+1);
            if(mode==199&&sinf(atan2f(dy,dx)*21+phase*4)<0)m=0;
            if(mode==74)m+=.5f*expf(-fabsf(band-.5f)*7)*sat(1-z*7)*sat(z*unit+1);
            out=mix(out,ink,sat(m));break;
        }
        case 76:case 77:case 81:{
            int offset=(int)fmaxf(1,unit*(mode==81?.004f:mode==76?.018f:.046f*random3(2,0,(int)(phase*15),seed)));
            out.c[0]=p[y*w+(x<offset?0:x-offset)].c[0];
            out.c[2]=p[y*w+(x+offset>=w?w-1:x+offset)].c[2];
            if(mode==81)for(int c=0;c<3;c++)out.c[c]=quant((out.c[c]*.73f+.27f*luma(p[i]))*(y%3?.95f:.75f)+random3(x,y,phase*15,seed)*30);
            break;
        }
        case 79:case 66:
            for(int c=0;c<3;c++)out.c[c]=quant(out.c[c]*(y%4==0?.53f:1.f));
            break;
        case 82:case 83:case 86:case 87:
            if(mode==87)X+=unit*.095f*(noise(0,v*54,phase*6,seed)-.5f);
            else if(mode==86)X+=v>.87f?(random3(0,y/3,phase*24,seed)-.5f)*unit*.19f:0;
            else{
                a=random3(mode==83?u*10:0,v*21,phase*14,seed);
                if(a>.74f){X+=unit*(a-.87f);if(mode==83){X=floorf(X/8)*8;Y=y/8*8;}}
            }
            out=sample(p,w,h,X,Y);break;
        case 88:case 89:case 90:case 200:{
            a=mode==88?(q?luma(q[i])/255:floorf(v*12)/11.f):clouds(u*6,v*7,mode==89?0:phase,seed);
            if(mode==90){
                int yy=clamp(y-h*.23f*sq(a),0,h-1);
                out=time_sample(frames,count,yy*w+x,a);
            }else if(mode==200){
                Pixel prior=time_sample(frames,count,i,a);
                prior.c[3]=quant(prior.c[3]*(1-a)*.85f);
                out=mix(prior,out,out.c[3]/255.f);
            }else if(mode==89){
                int pick=(int)(a*(count-1)+.5f);
                out=frames[pick][i];
            }else out=time_sample(frames,count,i,a);
            break;
        }
        case 24:case 91:case 92:case 94:case 97:case 98:case 99:case 101:case 102:case 103:case 104:case 105:
            switch(mode){
            case 24:case 91:case 92:
                a=1+(mode==24?.16f*sinf(phase*TAU):mode==91?-.48f:.62f)*expf(-r*r*3);
                X=cx+dx*a;Y=cy+dy*a;break;
            case 94:X-=unit*.18f*expf(-sq(r*4));Y+=unit*.12f*expf(-sq(r*4));break;
            case 97:X+=unit*.035f*sinf(v*TAU*4-phase*5);break;
            case 98:
                a=3*expf(-r*r*10);
                X=cx+dx*cosf(a)-dy*sinf(a);Y=cy+dy*cosf(a)+dx*sinf(a);break;
            case 99:
                a=1-.6f*smooth((radius-r)*18);X=cx+dx*a;Y=cy+dy*a;break;
            case 101:X+=unit*.044f*(noise(u*7,v*9+phase,phase*2,seed)-.5f);break;
            case 102:X+=unit*.085f*sinf(t*19+v*6)*sq(1-t);Y+=h*.03f*sinf(t*21+u*5)*sq(1-t);break;
            case 103:
                X=frac(atan2f(dx,-dy)/TAU+.5f)*w;
                Y=h*(1-sat(d/diag*1.18f));break;
            case 104:
                a=fabsf(frac(atan2f(dy,dx)/TAU*6)-.5f)*TAU/6;
                X=w*.5f+d*cosf(a)*.58f;Y=h*.5f+d*sinf(a);break;
            case 105:{
                float gx=dist[i+(x<w-1)]-dist[i-(x>0)],gy=dist[i+(y<h-1)*w]-dist[i-(y>0)*w];
                a=unit*.085f*(noise(u*11,v*11,phase*3,seed)-.5f)*expf(-fabsf(dist[i])*8/unit);
                X+=gx*a;Y+=gy*a;break;
            }}
            X=lerp(x,X,str);Y=lerp(y,Y,str);
            dst[i]=sample(p,w,h,X,Y);continue;
        case 124:case 125:case 126:{
            float z=u+t;
            if(z<1)out=sample(p,w,h,(mode==125?u:z)*w-.5f,y);
            else out=sample(q,w,h,(mode==126?u:z-1)*w-.5f,y);
            break;
        }
        case 127:case 128:case 129:case 130:case 142:case 143:case 144:case 145:case 146:case 150:{
            if(mode==127)a=u;
            if(mode==128)a=(u+v)*.5f;
            if(mode==129)a=d/diag;
            if(mode==130)a=1-d/diag;
            if(mode==142)a=2*fabsf(frac(u*10)-.5f);
            if(mode==143)a=frac(atan2f(dx,-dy)/TAU);
            if(mode==144)a=1-luma(p[i])/255;
            if(mode==145||mode==150)a=clouds(u*9,v*9,0,seed);
            if(mode==146)a=.74f*d/diag+.26f*clouds(u*13,v*13,0,seed);
            m=smooth((t*1.05f-a)*20);
            if(mode==150&&!dist){out=(Pixel){{0,0,0,quant(m*255)}};break;}
            out=mix(p[i],q[i],m);
            if(mode==150){
                float f=fabsf(dist[i])/unit;
                out=mix(out,ink,expf(-f*75));
                out=mix(out,(Pixel){{255,246,161,255}},expf(-f*230));
            }
            break;
        }
        case 131:case 132:{
            a=(u<.5f?1:-1)*w*.5f;
            if(mode==131)out=fabsf(u-.5f)<t*.5f?q[i]:sample(p,w,h,x+a*t,y);
            else out=fabsf(u-.5f)>(1-t)*.5f?sample(q,w,h,x+a*(1-t),y):p[i];
            break;
        }
        case 133:
            if(fabsf(u-.5f)>(1-t)*.5f&&fabsf(v-.5f)>(1-t)*.5f)
                out=sample(q,w,h,x+(u<.5f?1:-1)*w*(1-t)*.5f,y+(v<.5f?1:-1)*h*(1-t)*.5f);
            break;
        case 141:{
            float sn=sinf(t*TAU*.25f),cs=cosf(t*TAU*.25f);
            float edge=cs/(sn+cs),z=u<edge?u/edge:(u-edge)/(1-edge);
            float depth=u<edge?(1-z)*sn:z*cs;
            float yy=(v-.5f)*(1+.36f*depth)+.5f;
            if(yy<0||yy>1)out=(Pixel){{0,0,0,255}};
            else{
                out=sample(u<edge?p:q,w,h,z*w-.5f,yy*h-.5f);
                for(int k=0;k<3;k++)out.c[k]=quant(out.c[k]*(1-depth*.4f));
            }break;
        }
        case 149:{
            a=d/diag;
            float lag=sat(.5f+.42f*sinf(a*19-t*TAU));
            Pixel left=time_sample(frames,count/2,i,lag);
            Pixel right=time_sample(frames+count/2,count/2,i,lag);
            out=mix(left,right,smooth(.5f+(t-a)*6));break;
        }
        default:break;
        }
        dst[i]=str>=1?out:mix(p[i],out,str);
    }
}
