# Every version tested

25 ideas, 236 versions, 76 of them made money. Costs included. $25,000 start, at most 0.5% of the account at risk on a trade.

These are the tuning years, where every version was tried, so the best ones look better than they are. What counts is in [REPORT.md](REPORT.md).
Made by `python3 versions.py` from the saved outputs.

## Round 1: any stock or fund, 2016-2024

**S1. Index breakout** (band, fund, sides, minutes): 24 versions, 24 made money ([output](results/s1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.75 SPY both 30 | 2,759 | +$1,257 | +0.5% | 33% | 1.02 | -18.1% |
| 0.75 SPY both 60 | 1,996 | +$3,881 | +1.6% | 39% | 1.07 | -12.6% |
| 0.75 SPY long 30 | 1,408 | +$3,648 | +1.5% | 37% | 1.12 | -6.8% |
| 0.75 SPY long 60 | 1,047 | +$5,620 | +2.3% | 43% | 1.21 | -4.1% |
| 0.75 QQQ both 30 | 2,703 | +$10,137 | +3.9% | 36% | 1.14 | -12.9% |
| 0.75 QQQ both 60 | 1,999 | +$11,932 | +4.4% | 42% | 1.18 | -9.2% |
| 0.75 QQQ long 30 | 1,358 | +$7,090 | +2.8% | 39% | 1.21 | -4.7% |
| 0.75 QQQ long 60 | 1,025 | +$7,802 | +3.1% | 46% | 1.25 | -3.5% |
| 1.0 SPY both 30 | 2,172 | +$4,208 | +1.7% | 36% | 1.08 | -15.3% |
| 1.0 SPY both 60 | 1,589 | +$4,619 | +1.9% | 41% | 1.10 | -12.8% |
| 1.0 SPY long 30 | 1,104 | +$4,020 | +1.7% | 40% | 1.18 | -5.0% |
| 1.0 SPY long 60 | 826 | +$4,753 | +2.0% | 46% | 1.24 | -5.2% |
| 1.0 QQQ both 30 | 2,134 | +$11,746 | +4.4% | 38% | 1.20 | -8.6% |
| 1.0 QQQ both 60 | 1,567 | +$13,163 | +4.8% | 43% | 1.25 | -5.6% |
| 1.0 QQQ long 30 | 1,077 | +$7,113 | +2.8% | 42% | 1.29 | -4.0% |
| 1.0 QQQ long 60 | 805 | +$9,445 | +3.6% | 47% | 1.43 | -2.9% |
| 1.25 SPY both 30 | 1,669 | +$5,953 | +2.4% | 37% | 1.14 | -7.3% |
| 1.25 SPY both 60 | 1,225 | +$6,631 | +2.7% | 43% | 1.18 | -6.1% |
| 1.25 SPY long 30 | 819 | +$3,884 | +1.6% | 41% | 1.23 | -3.2% |
| 1.25 SPY long 60 | 614 | +$5,334 | +2.2% | 49% | 1.36 | -3.7% |
| 1.25 QQQ both 30 | 1,699 | +$9,056 | +3.5% | 39% | 1.20 | -7.0% |
| 1.25 QQQ both 60 | 1,239 | +$10,706 | +4.0% | 44% | 1.26 | -5.3% |
| 1.25 QQQ long 30 | 863 | +$5,012 | +2.1% | 42% | 1.27 | -3.2% |
| 1.25 QQQ long 60 | 625 | +$6,945 | +2.8% | 49% | 1.45 | -2.2% |

**S2. Opening-range breakout** (stocks a day, stop, sides): 18 versions, 5 made money ([output](results/s2.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 5 10% ATR both | 8,682 | -$24,964 | -51.8% | 7% | 0.46 | -99.9% |
| 5 10% ATR long | 4,244 | -$24,109 | -31.0% | 7% | 0.40 | -96.4% |
| 5 25% ATR both | 8,680 | -$23,339 | -26.0% | 23% | 0.85 | -93.6% |
| 5 25% ATR long | 4,243 | -$21,662 | -20.1% | 23% | 0.75 | -86.8% |
| 5 candle both | 8,680 | +$55,147 | +13.8% | 44% | 1.07 | -24.0% |
| 5 candle long | 4,244 | +$115 | +0.1% | 43% | 1.00 | -33.0% |
| 10 10% ATR both | 17,433 | -$24,900 | -45.9% | 9% | 0.51 | -99.6% |
| 10 10% ATR long | 8,661 | -$23,378 | -26.2% | 9% | 0.47 | -93.5% |
| 10 25% ATR both | 17,428 | -$22,999 | -24.5% | 24% | 0.86 | -92.3% |
| 10 25% ATR long | 8,660 | -$20,471 | -17.3% | 24% | 0.79 | -82.3% |
| 10 candle both | 17,413 | +$61,256 | +14.8% | 44% | 1.05 | -26.9% |
| 10 candle long | 8,661 | +$992 | +0.4% | 43% | 1.00 | -31.7% |
| 20 10% ATR both | 35,066 | -$24,847 | -43.3% | 10% | 0.51 | -99.4% |
| 20 10% ATR long | 17,676 | -$22,921 | -24.2% | 10% | 0.51 | -91.7% |
| 20 25% ATR both | 35,062 | -$23,317 | -25.9% | 26% | 0.85 | -93.5% |
| 20 25% ATR long | 17,675 | -$19,539 | -15.6% | 26% | 0.81 | -78.7% |
| 20 candle both | 35,050 | +$1,806 | +0.8% | 43% | 1.00 | -37.2% |
| 20 candle long | 17,676 | -$9,308 | -5.1% | 42% | 0.96 | -47.6% |

**S3. Gapper short** (gap, minimum price, exit): 12 versions, 4 made money ([output](results/s3.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.4 3.0 2R | 918 | -$9,015 | -4.9% | 53% | 0.78 | -36.1% |
| 1.4 3.0 close | 918 | -$9,211 | -5.0% | 53% | 0.78 | -36.8% |
| 1.4 5.0 2R | 681 | -$8,671 | -4.6% | 51% | 0.74 | -35.8% |
| 1.4 5.0 close | 681 | -$8,606 | -4.6% | 51% | 0.74 | -35.4% |
| 1.6 3.0 2R | 645 | -$818 | -0.4% | 57% | 0.98 | -17.7% |
| 1.6 3.0 close | 645 | -$896 | -0.4% | 57% | 0.97 | -16.0% |
| 1.6 5.0 2R | 471 | -$1,627 | -0.7% | 57% | 0.94 | -15.6% |
| 1.6 5.0 close | 471 | -$1,679 | -0.8% | 57% | 0.93 | -14.5% |
| 2.0 3.0 2R | 328 | +$4,768 | +2.0% | 60% | 1.27 | -5.1% |
| 2.0 3.0 close | 328 | +$5,167 | +2.1% | 60% | 1.29 | -5.1% |
| 2.0 5.0 2R | 239 | +$3,428 | +1.4% | 61% | 1.27 | -4.3% |
| 2.0 5.0 close | 239 | +$3,600 | +1.5% | 61% | 1.28 | -5.1% |

**S4. Momentum's A+ long** (gap, VWAP rule, target): 8 versions, 0 made money ([output](results/s4.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.3 1.1 1.5 | 894 | -$22,671 | -23.2% | 33% | 0.51 | -90.8% |
| 1.3 1.1 2.0 | 894 | -$23,096 | -24.9% | 27% | 0.53 | -92.5% |
| 1.3 0.0 1.5 | 4,209 | -$25,000 | -74.4% | 34% | 0.43 | -100.0% |
| 1.3 0.0 2.0 | 4,188 | -$25,000 | -74.5% | 30% | 0.47 | -100.0% |
| 1.6 1.1 1.5 | 651 | -$20,425 | -17.2% | 32% | 0.50 | -82.0% |
| 1.6 1.1 2.0 | 651 | -$21,428 | -19.5% | 25% | 0.51 | -86.0% |
| 1.6 0.0 1.5 | 1,529 | -$24,696 | -38.8% | 31% | 0.49 | -98.8% |
| 1.6 0.0 2.0 | 1,528 | -$24,765 | -40.5% | 27% | 0.52 | -99.1% |

**S5. Gap reversal** (stocks a side, gap, sides): 8 versions, 0 made money ([output](results/s5.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 5 0.02 both | 20,334 | -$23,679 | -27.9% | 46% | 0.85 | -94.9% |
| 5 0.02 long | 10,130 | -$24,291 | -32.7% | 44% | 0.72 | -97.3% |
| 5 0.04 both | 12,257 | -$22,217 | -21.7% | 45% | 0.83 | -89.3% |
| 5 0.04 long | 5,995 | -$23,249 | -25.6% | 42% | 0.68 | -93.1% |
| 10 0.02 both | 33,362 | -$21,991 | -21.0% | 47% | 0.89 | -89.2% |
| 10 0.02 long | 16,567 | -$23,895 | -29.3% | 45% | 0.81 | -95.9% |
| 10 0.04 both | 15,296 | -$18,395 | -13.8% | 46% | 0.88 | -75.6% |
| 10 0.04 long | 7,404 | -$21,269 | -19.1% | 43% | 0.77 | -85.4% |

## Round 2: small caps, 2016-2024

**C1. Afternoon breakout** (start, distance from the high, exit): 8 versions, 0 made money ([output](results/c1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 12:00 0.8 2R | 1,270 | -$6,031 | -3.0% | 41% | 0.91 | -31.4% |
| 12:00 0.8 close | 1,270 | -$8,629 | -4.6% | 38% | 0.88 | -41.2% |
| 12:00 0.9 2R | 1,001 | -$7,177 | -3.7% | 41% | 0.87 | -32.1% |
| 12:00 0.9 close | 1,001 | -$9,350 | -5.1% | 38% | 0.83 | -41.8% |
| 1:00 0.8 2R | 1,154 | -$6,418 | -3.2% | 41% | 0.90 | -36.1% |
| 1:00 0.8 close | 1,154 | -$9,789 | -5.4% | 38% | 0.85 | -46.1% |
| 1:00 0.9 2R | 973 | -$7,676 | -4.0% | 40% | 0.86 | -36.6% |
| 1:00 0.9 close | 973 | -$11,093 | -6.3% | 37% | 0.79 | -48.3% |

**C2. Day two** (up yesterday, breakout of, exit): 8 versions, 0 made money ([output](results/c2.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.2 first 5 2R | 1,632 | -$18,247 | -13.6% | 38% | 0.75 | -74.5% |
| 1.2 first 5 close | 1,632 | -$20,526 | -17.4% | 31% | 0.69 | -87.0% |
| 1.2 yesterday 2R | 1,008 | -$12,684 | -7.6% | 38% | 0.78 | -52.9% |
| 1.2 yesterday close | 1,008 | -$13,890 | -8.6% | 32% | 0.75 | -69.3% |
| 1.4 first 5 2R | 685 | -$10,543 | -5.9% | 37% | 0.75 | -47.2% |
| 1.4 first 5 close | 685 | -$10,529 | -5.9% | 28% | 0.74 | -61.5% |
| 1.4 yesterday 2R | 372 | -$3,221 | -1.5% | 40% | 0.88 | -21.7% |
| 1.4 yesterday close | 372 | -$939 | -0.4% | 30% | 0.97 | -38.9% |

**C3. Panic bounce** (drop, time, exit): 8 versions, 0 made money ([output](results/c3.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.25 early 2R | 1,220 | -$19,622 | -15.7% | 35% | 0.62 | -78.5% |
| 0.25 early close | 1,220 | -$21,405 | -19.4% | 31% | 0.56 | -85.6% |
| 0.25 midday 2R | 2,090 | -$22,812 | -23.7% | 36% | 0.60 | -91.9% |
| 0.25 midday close | 2,090 | -$23,466 | -26.7% | 33% | 0.55 | -94.4% |
| 0.4 early 2R | 375 | -$9,325 | -5.1% | 33% | 0.64 | -37.3% |
| 0.4 early close | 375 | -$11,457 | -6.6% | 29% | 0.57 | -45.8% |
| 0.4 midday 2R | 617 | -$15,922 | -10.7% | 31% | 0.52 | -64.9% |
| 0.4 midday close | 617 | -$15,712 | -10.4% | 28% | 0.56 | -63.8% |

**C4. First red day (short)** (run, open, exit): 8 versions, 0 made money ([output](results/c4.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.5 any 2R | 4,348 | -$24,999 | -68.6% | 33% | 0.36 | -100.0% |
| 1.5 any close | 4,348 | -$25,000 | -70.2% | 31% | 0.36 | -100.0% |
| 1.5 gap up 2R | 1,437 | -$23,287 | -25.8% | 36% | 0.42 | -93.2% |
| 1.5 gap up close | 1,437 | -$23,554 | -27.2% | 34% | 0.40 | -94.3% |
| 2.0 any 2R | 2,126 | -$24,373 | -33.7% | 40% | 0.52 | -97.5% |
| 2.0 any close | 2,125 | -$24,538 | -35.9% | 37% | 0.53 | -98.2% |
| 2.0 gap up 2R | 641 | -$13,023 | -7.9% | 43% | 0.61 | -52.6% |
| 2.0 gap up close | 641 | -$14,173 | -8.9% | 41% | 0.58 | -57.2% |

**C5. Small-cap index breakout** (band, fund, sides, minutes): 12 versions, 1 made money ([output](results/c5.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.75 IWM both 30 | 3,157 | -$6,989 | -3.6% | 35% | 0.90 | -33.0% |
| 0.75 IWM both 60 | 2,262 | -$4,333 | -2.1% | 38% | 0.93 | -23.5% |
| 0.75 IWM long 30 | 1,558 | -$5,455 | -2.7% | 35% | 0.84 | -24.8% |
| 0.75 IWM long 60 | 1,128 | -$3,671 | -1.8% | 38% | 0.88 | -18.7% |
| 1.0 IWM both 30 | 2,436 | -$4,635 | -2.3% | 35% | 0.92 | -24.9% |
| 1.0 IWM both 60 | 1,734 | -$1,744 | -0.8% | 40% | 0.97 | -14.2% |
| 1.0 IWM long 30 | 1,171 | -$2,641 | -1.2% | 36% | 0.91 | -13.4% |
| 1.0 IWM long 60 | 848 | -$463 | -0.2% | 41% | 0.98 | -10.1% |
| 1.25 IWM both 30 | 1,841 | -$5,962 | -3.0% | 35% | 0.87 | -25.2% |
| 1.25 IWM both 60 | 1,345 | -$3,258 | -1.5% | 41% | 0.92 | -14.3% |
| 1.25 IWM long 30 | 866 | -$2,384 | -1.1% | 38% | 0.89 | -11.9% |
| 1.25 IWM long 60 | 636 | +$77 | +0.0% | 44% | 1.00 | -6.2% |

## Round 3: Momentum's way, small caps, 2018-2024 (K1 from 2016)

**K1. Flush candle** (support, stocks, exit): 8 versions, 0 made money ([output](results/k1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| any all 2R | 6,943 | -$25,000 | -87.5% | 22% | 0.37 | -100.0% |
| any all pieces | 7,086 | -$25,000 | -90.8% | 31% | 0.22 | -100.0% |
| any leader 2R | 4,119 | -$25,000 | -71.5% | 22% | 0.37 | -100.0% |
| any leader pieces | 4,191 | -$25,000 | -75.6% | 31% | 0.21 | -100.0% |
| support all 2R | 5,862 | -$25,000 | -83.6% | 21% | 0.38 | -100.0% |
| support all pieces | 6,015 | -$25,000 | -87.0% | 31% | 0.24 | -100.0% |
| support leader 2R | 3,375 | -$24,998 | -64.8% | 21% | 0.38 | -100.0% |
| support leader pieces | 3,438 | -$24,999 | -68.3% | 31% | 0.23 | -100.0% |

**K2. The model picks the flush candles** (which ones, exit): 4 versions, 0 made money ([output](results/k2.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| profit 2R | 742 | -$19,613 | -19.7% | 26% | 0.53 | -78.6% |
| top 2% 2R | 143 | -$7,607 | -5.1% | 21% | 0.45 | -32.1% |
| profit pieces | 266 | -$12,744 | -9.7% | 34% | 0.32 | -51.1% |
| top 2% pieces | 147 | -$9,003 | -6.2% | 33% | 0.28 | -36.3% |

**K3. The model buys at any minute** (which ones, exit): 4 versions, 0 made money ([output](results/k3.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| profit 2R | 3,694 | -$23,959 | -36.5% | 34% | 0.70 | -96.2% |
| profit none | 2,601 | -$24,939 | -57.7% | 14% | 0.38 | -99.8% |
| top 2% 2R | 3,201 | -$21,184 | -23.6% | 35% | 0.83 | -85.3% |
| top 2% none | 737 | -$18,130 | -16.9% | 15% | 0.71 | -72.6% |

**K4. The model shorts** (which ones, exit): 4 versions, 2 made money ([output](results/k4.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| profit 2R | 5,943 | -$24,833 | -51.2% | 49% | 0.65 | -99.3% |
| profit none | 5,903 | -$24,857 | -52.2% | 43% | 0.75 | -99.5% |
| top 2% 2R | 930 | +$29,289 | +11.7% | 59% | 1.42 | -5.9% |
| top 2% none | 859 | +$47,384 | +16.4% | 55% | 1.49 | -6.5% |

**K5. Waiting bid** (ranges under the price, stocks, target): 8 versions, 0 made money ([output](results/k5.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.5 any 0.5 | 20,307 | -$25,000 | -97.4% | 51% | 0.34 | -100.0% |
| 1.5 any 1.0 | 18,247 | -$25,000 | -98.1% | 39% | 0.34 | -100.0% |
| 1.5 trend 0.5 | 19,472 | -$25,000 | -97.6% | 52% | 0.37 | -100.0% |
| 1.5 trend 1.0 | 17,885 | -$25,000 | -98.0% | 40% | 0.39 | -100.0% |
| 2.5 any 0.5 | 17,806 | -$25,000 | -97.3% | 51% | 0.28 | -100.0% |
| 2.5 any 1.0 | 16,291 | -$25,000 | -100.0% | 40% | 0.31 | -100.0% |
| 2.5 trend 0.5 | 10,532 | -$25,000 | -80.9% | 53% | 0.40 | -100.0% |
| 2.5 trend 1.0 | 10,104 | -$25,000 | -84.1% | 42% | 0.38 | -100.0% |

**K6. The model places the bids** (ranges under the price, target, which ones): 8 versions, 4 made money ([output](results/k6.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.5 0.5 profit | 3,370 | -$5,718 | -3.6% | 66% | 0.96 | -34.1% |
| 1.5 0.5 top 2% | 530 | +$157 | +0.1% | 65% | 1.01 | -10.6% |
| 1.5 1.0 profit | 2,521 | -$1,054 | -0.6% | 55% | 0.99 | -31.7% |
| 1.5 1.0 top 2% | 613 | +$2,330 | +1.3% | 55% | 1.07 | -12.7% |
| 2.5 0.5 profit | 4,299 | -$701 | -0.4% | 64% | 1.00 | -26.3% |
| 2.5 0.5 top 2% | 154 | +$4,160 | +2.2% | 79% | 2.15 | -2.0% |
| 2.5 1.0 profit | 2,887 | -$7,267 | -4.8% | 53% | 0.92 | -48.7% |
| 2.5 1.0 top 2% | 253 | +$3,453 | +1.9% | 60% | 1.31 | -4.9% |

## Round 4: the model's best shorts, small caps, 2018-2024

**F1. Best shorts that can probably be borrowed** (scores, last entry, exit): 12 versions, 12 made money ([output](results/f1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| top 1% until 11:00 2R | 243 | +$11,971 | +5.8% | 66% | 1.82 | -2.2% |
| top 1% until 11:00 none | 208 | +$13,380 | +6.3% | 61% | 1.92 | -4.4% |
| top 2% until 11:00 2R | 425 | +$20,648 | +9.0% | 64% | 1.75 | -2.7% |
| top 2% until 11:00 none | 368 | +$26,585 | +10.9% | 60% | 1.86 | -4.7% |
| top 4% until 11:00 2R | 759 | +$21,308 | +9.2% | 61% | 1.36 | -8.0% |
| top 4% until 11:00 none | 652 | +$28,158 | +11.4% | 56% | 1.41 | -6.7% |
| top 1% until 15:00 2R | 388 | +$12,990 | +6.2% | 61% | 1.54 | -5.0% |
| top 1% until 15:00 none | 344 | +$14,079 | +6.6% | 55% | 1.54 | -9.4% |
| top 2% until 15:00 2R | 676 | +$18,837 | +8.4% | 60% | 1.42 | -5.4% |
| top 2% until 15:00 none | 610 | +$22,979 | +9.8% | 54% | 1.42 | -9.8% |
| top 4% until 15:00 2R | 1,132 | +$24,960 | +10.4% | 59% | 1.28 | -7.2% |
| top 4% until 15:00 none | 1,029 | +$15,048 | +7.0% | 51% | 1.15 | -11.9% |

## Round 5: a plan drawn the night before, small caps, 2016-2024

**N1. The night plan** (up yesterday, stop, target): 8 versions, 0 made money ([output](results/n1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.2 0.05 1.5 | 820 | -$9,657 | -5.3% | 44% | 0.81 | -41.6% |
| 1.2 0.05 3.0 | 820 | -$11,931 | -7.0% | 36% | 0.78 | -48.3% |
| 1.2 0.1 1.5 | 820 | -$4,262 | -2.1% | 44% | 0.88 | -26.0% |
| 1.2 0.1 3.0 | 820 | -$6,667 | -3.4% | 41% | 0.82 | -29.4% |
| 1.4 0.05 1.5 | 265 | -$8,341 | -4.4% | 37% | 0.60 | -34.4% |
| 1.4 0.05 3.0 | 265 | -$8,542 | -4.5% | 28% | 0.64 | -34.7% |
| 1.4 0.1 1.5 | 265 | -$1,509 | -0.7% | 44% | 0.90 | -15.2% |
| 1.4 0.1 3.0 | 265 | -$3,508 | -1.7% | 37% | 0.80 | -18.8% |

## Round 6: Momentum's way from his own articles, small caps, 2016-2024

**H1. His way after the bell** (setup, room, exit): 12 versions, 0 made money ([output](results/h1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| flush any room 2R | 2,297 | -$24,899 | -45.9% | 29% | 0.53 | -99.6% |
| flush any room his | 2,476 | -$24,970 | -52.7% | 13% | 0.27 | -99.9% |
| flush 2R of room 2R | 1,303 | -$24,244 | -32.3% | 29% | 0.51 | -97.0% |
| flush 2R of room his | 1,374 | -$24,707 | -39.0% | 11% | 0.23 | -98.8% |
| pullback any room 2R | 4,571 | -$25,000 | -75.0% | 27% | 0.50 | -100.0% |
| pullback any room his | 4,974 | -$25,000 | -77.5% | 15% | 0.31 | -100.0% |
| pullback 2R of room 2R | 2,657 | -$24,997 | -63.4% | 26% | 0.44 | -100.0% |
| pullback 2R of room his | 2,911 | -$24,999 | -67.9% | 12% | 0.26 | -100.0% |
| retest any room 2R | 431 | -$18,377 | -13.7% | 23% | 0.41 | -73.5% |
| retest any room his | 476 | -$17,819 | -13.0% | 15% | 0.25 | -71.3% |
| retest 2R of room 2R | 66 | -$4,818 | -2.4% | 26% | 0.43 | -19.6% |
| retest 2R of room his | 67 | -$4,896 | -2.4% | 13% | 0.30 | -22.2% |

## Round 7: what the rest of his articles add, small caps, 2016-2024 (M4 and M5 from 2018)

**M1. After a pause** (paused on the way, entry, exit): 8 versions, 0 made money ([output](results/m1.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| up first tick quick | 2,458 | -$13,616 | -8.4% | 48% | 0.87 | -59.1% |
| up first tick 2R | 2,342 | -$20,222 | -16.8% | 35% | 0.79 | -83.0% |
| up reclaim quick | 1,294 | -$21,175 | -18.9% | 39% | 0.60 | -84.7% |
| up reclaim 2R | 1,277 | -$22,958 | -24.3% | 29% | 0.61 | -91.8% |
| down first tick quick | 1,326 | -$15,456 | -10.2% | 41% | 0.70 | -62.8% |
| down first tick 2R | 1,287 | -$20,599 | -17.6% | 33% | 0.59 | -83.0% |
| down reclaim quick | 848 | -$20,784 | -18.0% | 37% | 0.45 | -83.1% |
| down reclaim 2R | 830 | -$22,071 | -21.2% | 28% | 0.47 | -88.3% |

**M2. The wick** (chart, stocks, exit): 8 versions, 0 made money ([output](results/m2.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1-minute every stock 2R | 5,946 | -$25,000 | -89.5% | 28% | 0.44 | -100.0% |
| 1-minute every stock his | 5,587 | -$25,000 | -89.4% | 15% | 0.29 | -100.0% |
| 1-minute his checks 2R | 1,558 | -$24,805 | -41.8% | 29% | 0.47 | -99.3% |
| 1-minute his checks his | 1,545 | -$24,850 | -43.4% | 17% | 0.40 | -99.4% |
| 5-minute every stock 2R | 2,003 | -$24,558 | -36.2% | 31% | 0.56 | -98.3% |
| 5-minute every stock his | 2,060 | -$24,695 | -38.8% | 23% | 0.48 | -98.8% |
| 5-minute his checks 2R | 738 | -$18,617 | -14.1% | 32% | 0.61 | -75.0% |
| 5-minute his checks his | 760 | -$20,332 | -17.0% | 22% | 0.47 | -81.7% |

**M3. The failed bounce (short)** (volume, stop, exit): 8 versions, 0 made money ([output](results/m3.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| any volume bounce 2R | 797 | -$19,205 | -15.0% | 41% | 0.53 | -76.9% |
| any volume bounce none | 796 | -$20,019 | -16.4% | 37% | 0.51 | -80.4% |
| any volume day high 2R | 736 | -$10,651 | -6.0% | 47% | 0.62 | -42.8% |
| any volume day high none | 736 | -$10,658 | -6.0% | 47% | 0.62 | -42.8% |
| more volume bounce 2R | 437 | -$15,597 | -10.3% | 39% | 0.43 | -62.7% |
| more volume bounce none | 437 | -$16,476 | -11.3% | 36% | 0.39 | -66.6% |
| more volume day high 2R | 425 | -$7,226 | -3.7% | 45% | 0.57 | -29.6% |
| more volume day high none | 425 | -$7,230 | -3.7% | 45% | 0.57 | -29.5% |

**M4. The best shorts, second edition** (score, first entry, scores): 12 versions, 12 made money ([output](results/m4.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| percent from 9:30 top 1% | 194 | +$12,524 | +6.0% | 69% | 2.20 | -2.6% |
| percent from 9:30 top 2% | 359 | +$20,732 | +9.0% | 66% | 1.95 | -3.1% |
| percent from 9:30 top 4% | 659 | +$23,077 | +9.8% | 63% | 1.48 | -5.1% |
| percent from 8:20 top 1% | 223 | +$10,292 | +5.1% | 65% | 1.77 | -3.5% |
| percent from 8:20 top 2% | 418 | +$21,671 | +9.3% | 65% | 1.83 | -5.0% |
| percent from 8:20 top 4% | 779 | +$27,996 | +11.4% | 62% | 1.46 | -6.3% |
| risk from 9:30 top 1% | 128 | +$7,702 | +3.9% | 67% | 2.11 | -2.8% |
| risk from 9:30 top 2% | 280 | +$13,994 | +6.6% | 64% | 1.82 | -2.8% |
| risk from 9:30 top 4% | 598 | +$27,076 | +11.1% | 63% | 1.57 | -4.4% |
| risk from 8:20 top 1% | 162 | +$10,337 | +5.1% | 69% | 2.15 | -2.5% |
| risk from 8:20 top 2% | 349 | +$20,544 | +9.0% | 65% | 1.90 | -4.9% |
| risk from 8:20 top 4% | 728 | +$34,330 | +13.2% | 62% | 1.55 | -4.2% |

**M5. Waiting bids, second edition** (ranges under the price, target, scores): 12 versions, 12 made money ([output](results/m5.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 2.5 0.5 top 1% | 98 | +$1,777 | +1.0% | 76% | 1.65 | -2.2% |
| 2.5 0.5 top 2% | 182 | +$1,371 | +0.8% | 72% | 1.22 | -3.6% |
| 2.5 0.5 top 4% | 390 | +$2,787 | +1.5% | 70% | 1.20 | -3.7% |
| 2.5 1.0 top 1% | 125 | +$4,849 | +2.6% | 69% | 2.04 | -2.7% |
| 2.5 1.0 top 2% | 256 | +$8,374 | +4.2% | 67% | 1.82 | -3.0% |
| 2.5 1.0 top 4% | 533 | +$11,083 | +5.4% | 62% | 1.45 | -5.7% |
| 4.0 0.5 top 1% | 42 | +$503 | +0.3% | 69% | 1.41 | -1.3% |
| 4.0 0.5 top 2% | 72 | +$777 | +0.4% | 67% | 1.36 | -1.9% |
| 4.0 0.5 top 4% | 144 | +$883 | +0.5% | 65% | 1.18 | -2.8% |
| 4.0 1.0 top 1% | 53 | +$1,204 | +0.7% | 66% | 1.70 | -1.5% |
| 4.0 1.0 top 2% | 95 | +$1,547 | +0.9% | 64% | 1.41 | -2.3% |
| 4.0 1.0 top 4% | 172 | +$740 | +0.4% | 59% | 1.10 | -3.6% |

## Round 8: the plans he names each evening, small caps, 2016-2024

**N2. Break, dip, hold** (stop, exit): 6 versions, 0 made money ([output](results/n2.txt))

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.05 1.5R | 849 | -$16,085 | -10.8% | 31% | 0.63 | -64.6% |
| 0.05 half | 849 | -$16,768 | -11.6% | 31% | 0.61 | -67.1% |
| 0.05 3R | 849 | -$15,330 | -10.0% | 24% | 0.69 | -61.3% |
| 0.1 1.5R | 849 | -$6,285 | -3.2% | 36% | 0.85 | -27.4% |
| 0.1 half | 849 | -$6,143 | -3.1% | 36% | 0.85 | -26.6% |
| 0.1 3R | 849 | -$4,921 | -2.4% | 34% | 0.89 | -24.0% |
