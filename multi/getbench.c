// One outstanding request. Check the complete wire response, including the value.
#include <arpa/inet.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <stdint.h>
#define KEYS 32768
#define LIMIT 2000000
static long latency[LIMIT];
static long now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*1000000000L+t.tv_nsec;
}
static int cmp(const void *a,const void *b) {
    long x=*(const long*)a,y=*(const long*)b;
    return (x>y)-(x<y);
}
int main(int argc,char **argv) {
    if(argc!=3) return 2;
    int redis=!strcmp(argv[1],"redis"), load=!strcmp(argv[2],"fill");
    int fd=socket(AF_INET,SOCK_STREAM,0),one=1;
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(redis?6379:11211),
                             .sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    alarm(55);
    if(connect(fd,(void*)&addr,sizeof addr)) {perror("connect");return 3;}
    setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
    char value[4097],req[4300],expected[4300],buf[4300];
    long start=load?now():atol(argv[2])*1000000000L;
    while(now()<start) usleep(100);
    long begin=now();
    if(!load && begin-start>50000000L) return 4;
    int n=0;
    while(load?n<KEYS:now()-start<6000000000L) {
        if(n>=LIMIT) return 5;
        int key=n%KEYS;
        memset(value,'a'+key%26,4096);
        snprintf(value,8,"%07d",key);
        value[7]='-'; value[4096]=0;
        int q,e;
        if(load) {
            q=sprintf(req,redis?"SET k%05d %s\r\n":"set k%05d 0 0 4096\r\n%s\r\n",key,value);
            e=sprintf(expected,"%s",redis?"+OK\r\n":"STORED\r\n");
        } else {
            q=sprintf(req,redis?"GET k%05d\r\n":"get k%05d\r\n",key);
            e=redis?sprintf(expected,"$4096\r\n%s\r\n",value):
              sprintf(expected,"VALUE k%05d 0 4096\r\n%s\r\nEND\r\n",key,value);
        }
        long t=now();
        if(send(fd,req,q,0)!=q) return 6;
        for(int pos=0;pos<e;) {
            int r=recv(fd,buf+pos,e-pos,0);
            if(r<=0 || memcmp(buf+pos,expected+pos,r)) {
                fprintf(stderr,"%s bad response key=%d\n",argv[1],key);return 7;
            }
            pos+=r;
        }
        latency[n++]=now()-t;
    }
    long elapsed=now()-begin;
    if(!load) {
        if(n<100 || elapsed>6100000000L) return 8;
        qsort(latency,n,sizeof(long),cmp);
        printf("%s n=%d ops_s=%.1f p50_us=%.2f p99_us=%.2f start_ns=%ld elapsed_ns=%ld\n",
            argv[1],n,n*1e9/elapsed,latency[(n-1)/2]/1e3,latency[(99*n-1)/100]/1e3,begin,elapsed);
    }
    return 0;
}
