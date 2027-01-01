# Excerpts of the C that Fang 1.1.0 (d384ded) makes

Made with `FANG_CC=tool/cc.sh CKEEP=DIR`; the whole files were deleted to save room.

## blur: the nine-step loop. The weights are built anew for each use, and every step tests the product, the sum, the index sum and the index

blur.c:3413

```c
{ u32 v325=({ u32 a326=(({ T28 s327; s327.a[0]=((u32)1ll); s327.a[1]=((u32)8ll); s327.a[2]=((u32)28ll); s327.a[3]=((u32)56ll); s327.a[4]=((u32)70ll); s327.a[5]=((u32)56ll); s327.a[6]=((u32)28ll); s327.a[7]=((u32)8ll); s327.a[8]=((u32)1ll); s327; })).a[l165],r326; if(UNLIKELY(__builtin_mul_overflow(a326,(u32)((u32)(*({ T15 b328=l152; i64 i328=({ i64 a329=l162,r329; if(UNLIKELY(__builtin_add_overflow(a329,(i64)(l165*3ll),&r329)))rt_over("fang/blur.fang:18:56"); r329; }); if(UNLIKELY((u64)i328>=(u64)b328.f1))rt_oob("fang/blur.fang:18:53",i328,b328.f1); &b328.f0.p[i328]; }))),&r326)))rt_over("fang/blur.fang:18:47"); r326; }); { u32 *d325=&l163; if(UNLIKELY(__builtin_add_overflow(*d325,v325,d325)))rt_over("fang/blur.fang:18:33"); } }
```

## nn: two index tests in each round, although the slices do not change in the loop

nn.c:3326

```c
}
```

## lu: the careful version of the inner loop

lu.c:3403

```c
{ f64 v333=l173,w333=(*({ T22 b334=(*l159); i64 i334=({ i64 a335=({ i64 a336=l165,r336; if(UNLIKELY(__builtin_mul_overflow(a336,(i64)l160,&r336)))rt_over("fang/lu.fang:21:57"); r336; }),r335; if(UNLIKELY(__builtin_add_overflow(a335,(i64)l175,&r335)))rt_over("fang/lu.fang:21:61"); r335; }); if(UNLIKELY((u64)i334>=(u64)b334.f1))rt_oob("fang/lu.fang:21:54",i334,b334.f1); &b334.f0.p[i334]; })); { f64 *d333=&(*({ T22 b337=(*l159); i64 i337=({ i64 a338=({ i64 a339=l172,r339; if(UNLIKELY(__builtin_mul_overflow(a339,(i64)l160,&r339)))rt_over("fang/lu.fang:21:37"); r339; }),r338; if(UNLIKELY(__builtin_add_overflow(a338,(i64)l175,&r338)))rt_over("fang/lu.fang:21:41"); r338; }); if(UNLIKELY((u64)i337>=(u64)b337.f1))rt_oob("fang/lu.fang:21:34",i337,b337.f1); &b337.f0.p[i337]; })); *d333=*d333-v333*w333; } }
```

## lu: the version with deferred tests; the index is still tested for each element, twice

lu.c:3398

```c
{ f64 v326=l173,w326=(*({ T22 b327=(*l159); i64 i327=({ i64 a328=({ i64 a329=l165,r329; if(UNLIKELY(__builtin_mul_overflow(a329,(i64)l160,&r329)))if(b325_1>>63)rt_over("fang/lu.fang:21:41"); else if(b325_2>>63)rt_over("fang/lu.fang:21:61"); else rt_over("fang/lu.fang:21:57"); r329; }),e328=l175; ({ u64 p2=(u64)a328,q2=(u64)e328,w2=(u64)(p2+q2); b325_2|=(u64)((p2^w2)&(q2^w2)); (i64)w2; }); }); if(UNLIKELY((u64)i327>=(u64)b327.f1))if(b325_1>>63)rt_over("fang/lu.fang:21:41"); else if(b325_2>>63)rt_over("fang/lu.fang:21:61"); else rt_oob("fang/lu.fang:21:54",i327,b327.f1); &b327.f0.p[i327]; })); { f64 *d326=&(*({ T22 b330=(*l159); i64 i330=({ i64 a331=({ i64 a332=l172,r332; if(UNLIKELY(__builtin_mul_overflow(a332,(i64)l160,&r332)))if(b325_1>>63)rt_over("fang/lu.fang:21:41"); else if(b325_2>>63)rt_over("fang/lu.fang:21:61"); else rt_over("fang/lu.fang:21:37"); r332; }),e331=l175; ({ u64 p1=(u64)a331,q1=(u64)e331,w1=(u64)(p1+q1); b325_1|=(u64)((p1^w1)&(q1^w1)); (i64)w1; }); }); if(UNLIKELY((u64)i330>=(u64)b330.f1))if(b325_1>>63)rt_over("fang/lu.fang:21:41"); else if(b325_2>>63)rt_over("fang/lu.fang:21:61"); else rt_oob("fang/lu.fang:21:34",i330,b330.f1); &b330.f0.p[i330]; })); *d326=*d326-v326*w326; } }
```

## grid: the four directions, a heap list made in each round

```c
S32 l57=({ T34 b168=F43(({ T32 *p169=(void*)F2(4*(i64)sizeof(*p169)); p169[0]=(T32){.f0=1ll,.f1=0ll,}; p169[1]=(T32){.f0=(-1ll),.f1=0ll,}; p169[2]=(T32){.f0=0ll,.f1=1ll,}; p169[3]=(T32){.f0=0ll,.f1=(-1ll),}; (S32){p169,4}; })); i64 x168=0,y168=b168.f1; (S32){b168.f0.p+x168,y168-x168}; }); (void)l57;
```
