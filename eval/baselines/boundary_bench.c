// Boundary round-trip cost: an in-process indirect call (what our Wasm import boundary costs per crossing) versus a
// pipe, a Unix-domain socket, and a TCP loopback round trip (what a separate-process split costs per crossing).
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
static volatile long sink;
__attribute__((noinline)) long callee(long x){return x+1;}
typedef long(*fn)(long);
static volatile fn pf=callee;

static double bench_call(long n){double t=now();for(long i=0;i<n;i++)sink=pf(i);return (now()-t)/n*1e9;} // ns

static double bench_fd(int rd,int wr,long n){char b=1;double t=now();
  for(long i=0;i<n;i++){ if(write(wr,&b,1)!=1)exit(2); if(read(rd,&b,1)!=1)exit(2);} return (now()-t)/n*1e9;}

// child echoes bytes on an fd pair
static void echo_loop(int rd,int wr,long n){char b;for(long i=0;i<n;i++){if(read(rd,&b,1)!=1)_exit(0);if(write(wr,&b,1)!=1)_exit(0);}_exit(0);}

int main(){
  long n=2000000;
  printf("in-process indirect call : %7.1f ns/crossing\n", bench_call(n));
  // pipe
  {int a[2],b[2];pipe(a);pipe(b); if(fork()==0){close(a[1]);close(b[0]);echo_loop(a[0],b[1],n);} close(a[0]);close(b[1]);
   printf("pipe round trip          : %7.1f ns/crossing\n", bench_fd(b[0],a[1],n/4)); }
  // unix socketpair
  {int s[2];socketpair(AF_UNIX,SOCK_STREAM,0,s); if(fork()==0){echo_loop(s[1],s[1],n);} 
   printf("unix socket round trip   : %7.1f ns/crossing\n", bench_fd(s[0],s[0],n/4)); }
  // tcp loopback
  {int ls=socket(AF_INET,SOCK_STREAM,0);int one=1;setsockopt(ls,SOL_SOCKET,SO_REUSEADDR,&one,sizeof one);
   struct sockaddr_in sa={0};sa.sin_family=AF_INET;sa.sin_addr.s_addr=inet_addr("127.0.0.1");sa.sin_port=0;
   bind(ls,(void*)&sa,sizeof sa);listen(ls,1);socklen_t sl=sizeof sa;getsockname(ls,(void*)&sa,&sl);
   if(fork()==0){int c=socket(AF_INET,SOCK_STREAM,0);connect(c,(void*)&sa,sizeof sa);int nd=1;setsockopt(c,IPPROTO_TCP,1,&nd,sizeof nd);echo_loop(c,c,n);}
   int cs=accept(ls,0,0);int nd=1;setsockopt(cs,IPPROTO_TCP,1,&nd,sizeof nd);
   printf("tcp loopback round trip  : %7.1f ns/crossing\n", bench_fd(cs,cs,n/8)); }
  return 0;
}
