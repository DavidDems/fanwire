---
type: reference
---

# 0x0Ab — Ratings: fit results

**Agent-facing.** The v1 fit of the Fanwire Rating ([[0x0A-ratings]]), made on 2026-12-21 from the dataset downloaded 2026-12-04. Rerun it with `scripts/ratings_fit.py` (see 0x0A "How to rerun the fit"). A human has not approved it until the PR says so.

## Fitted constants

Fit window 1981-82…2004-05; validation 2000-01…2004-05; reported on 2005-06…2025-26. Plus-minus weight 0.0 (chosen on validation log loss: 0.0: 0.60657, 0.002: 0.60657, 0.01: 0.60662, 0.05: 0.60667). Objective on the fit seasons: log loss 0.57950, plus-minus error 0.5728, ridge 0.00063.

| Constant | Value |
|---|---|
| weight fgm | 0.0500 |
| weight fga | -0.1500 |
| weight tpm | 0.1000 |
| weight tpa | 0.0000 |
| weight ftm | 0.0500 |
| weight fta | -0.0500 |
| weight oreb | 0.4000 |
| weight dreb | 0.3000 |
| weight ast | 0.4500 |
| weight stl | 0.6000 |
| weight blk | 0.3000 |
| weight tov | -0.6000 |
| weight pf | -0.1500 |
| weight pts | 0.3500 |
| K | 0.2500 |
| home edge H | 100.00 |
| R0 | 1437.50 |
| carryover | 0.8500 |
| uncertainty b | 1.2500 |
| uncertainty h | 20000.0 |
| provisional seconds | 36000 (not fitted: it does not change a forecast) |
| margin cap | None |
| spread rescale | True |
| projection games N | 6 |

## Lineup forecast against elo-mov-1

`elo-mov-1` here is replayed over the same games from 1979-80 (research Finding 3: the start changes its Brier by under 0.00001), so this is a like-for-like comparison, not production's stored record.

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| Fanwire Rating lineup | 18149 | 0.2072 | 0.6007 | 0.6724 | -0.00132 | -0.00182 to -0.00087 | 12 of 14 |
| elo-mov-1 | 18149 | 0.2085 | 0.6038 | 0.6700 | | | |

Calibration of the lineup forecast on the report window:

| Favourite's p | Games | Forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 2600 | 0.525 | 0.518 |
| 0.55–0.60 | 2653 | 0.575 | 0.556 |
| 0.60–0.65 | 2678 | 0.625 | 0.617 |
| 0.65–0.70 | 2606 | 0.675 | 0.665 |
| 0.70–0.75 | 2246 | 0.725 | 0.723 |
| 0.75–0.80 | 2012 | 0.774 | 0.765 |
| 0.80–0.85 | 1659 | 0.824 | 0.806 |
| 0.85–0.90 | 1165 | 0.873 | 0.869 |
| 0.90–1.00 | 530 | 0.921 | 0.915 |

## Team-model terms

Each variant of the team Elo on the same games, against `elo-mov-1`, for `PREDICTIONS-013`:

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| margin rating | 18149 | 0.2390 | 0.6960 | 0.6311 | +0.03050 | +0.02787 to +0.03285 | 0 of 14 |
| back-to-back 30 | 18149 | 0.2083 | 0.6032 | 0.6717 | -0.00022 | -0.00047 to +0.00003 | 10 of 14 |
| rolling home edge | 18149 | 0.2080 | 0.6026 | 0.6703 | -0.00052 | -0.00084 to -0.00025 | 12 of 14 |
| all three | 18149 | 0.2386 | 0.6940 | 0.6312 | +0.03010 | +0.02760 to +0.03235 | 0 of 14 |

## Era check

The seconds-weighted spread of end-of-season ratings should not jump at 1996-97 (plus-minus starts) or at a rule change:

| Season | Spread (Elo) |
|---|---|
| 1979-80 | 125.7 |
| 1980-81 | 124.9 |
| 1981-82 | 126.7 |
| 1982-83 | 133.4 |
| 1983-84 | 111.2 |
| 1984-85 | 130.2 |
| 1985-86 | 135.5 |
| 1986-87 | 141.9 |
| 1987-88 | 137.2 |
| 1988-89 | 151.5 |
| 1989-90 | 146.9 |
| 1990-91 | 142.3 |
| 1991-92 | 149.6 |
| 1992-93 | 140.1 |
| 1993-94 | 154.1 |
| 1994-95 | 138.3 |
| 1995-96 | 155.6 |
| 1996-97 | 150.2 |
| 1997-98 | 151.4 |
| 1998-99 | 121.8 |
| 1999-00 | 134.5 |
| 2000-01 | 136.6 |
| 2001-02 | 127.8 |
| 2002-03 | 130.8 |
| 2003-04 | 130.0 |
| 2004-05 | 129.3 |
| 2005-06 | 123.0 |
| 2006-07 | 128.8 |
| 2007-08 | 153.9 |
| 2008-09 | 142.4 |
| 2009-10 | 138.5 |
| 2010-11 | 133.2 |
| 2011-12 | 141.2 |
| 2012-13 | 137.7 |
| 2013-14 | 139.2 |
| 2014-15 | 144.7 |
| 2015-16 | 154.0 |
| 2016-17 | 139.1 |
| 2017-18 | 139.1 |
| 2018-19 | 153.8 |

Decade of each player's best season among the all-time top 100 peaks (from 1981-82):

| Decade | Players |
|---|---|
| 1980s | 22 |
| 1990s | 19 |
| 2000s | 28 |
| 2010s | 31 |

## Spot-check list

For the human's approval before anything is stored or shown. A season's lists count players with at least 200 minutes in it.

### Top 50 by all-time peak

| # | Player | Peak | Season |
|---|---|---|---|
| 1 | Michael Jordan | 2060 | 1995-96 |
| 2 | Stephen Curry | 2053 | 2016-17 |
| 3 | Giannis Antetokounmpo | 2052 | 2018-19 |
| 4 | Kevin Durant | 2039 | 2016-17 |
| 5 | LeBron James | 2014 | 2008-09 |
| 6 | Larry Bird | 2006 | 1985-86 |
| 7 | James Harden | 1990 | 2018-19 |
| 8 | Russell Westbrook | 1986 | 2015-16 |
| 9 | Shaquille O'Neal | 1980 | 2000-01 |
| 10 | Magic Johnson | 1978 | 1986-87 |
| 11 | Scottie Pippen | 1977 | 1995-96 |
| 12 | Tim Duncan | 1948 | 2004-05 |
| 13 | Toni Kukoc | 1942 | 1995-96 |
| 14 | Karl Malone | 1942 | 1996-97 |
| 15 | Draymond Green | 1941 | 2016-17 |
| 16 | Kawhi Leonard | 1933 | 2015-16 |
| 17 | Dirk Nowitzki | 1925 | 2006-07 |
| 18 | Kobe Bryant | 1922 | 2000-01 |
| 19 | Kevin Johnson | 1918 | 1988-89 |
| 20 | Chris Paul | 1912 | 2007-08 |
| 21 | Dwight Howard | 1910 | 2009-10 |
| 22 | Clyde Drexler | 1908 | 1991-92 |
| 23 | David Robinson | 1905 | 1994-95 |
| 24 | Kevin Garnett | 1885 | 2003-04 |
| 25 | Klay Thompson | 1885 | 2016-17 |
| 26 | Moses Malone | 1885 | 1982-83 |
| 27 | LaMarcus Aldridge | 1883 | 2015-16 |
| 28 | Chris Webber | 1880 | 2001-02 |
| 29 | Kareem Abdul-Jabbar | 1880 | 1985-86 |
| 30 | Dennis Rodman | 1880 | 1995-96 |
| 31 | Kevin McHale | 1879 | 1985-86 |
| 32 | Julius Erving | 1878 | 1982-83 |
| 33 | John Stockton | 1871 | 1994-95 |
| 34 | Rajon Rondo | 1870 | 2008-09 |
| 35 | Steve Nash | 1869 | 2006-07 |
| 36 | Pau Gasol | 1865 | 2008-09 |
| 37 | Charles Barkley | 1864 | 1992-93 |
| 38 | Hakeem Olajuwon | 1864 | 1992-93 |
| 39 | Ron Harper | 1860 | 1995-96 |
| 40 | Horace Grant | 1860 | 1991-92 |
| 41 | Gary Payton | 1858 | 1997-98 |
| 42 | Blake Griffin | 1857 | 2014-15 |
| 43 | Joel Embiid | 1857 | 2018-19 |
| 44 | Tony Parker | 1855 | 2011-12 |
| 45 | Manu Ginobili | 1854 | 2006-07 |
| 46 | Jeff Hornacek | 1853 | 1989-90 |
| 47 | Clint Capela | 1852 | 2018-19 |
| 48 | Dwyane Wade | 1845 | 2011-12 |
| 49 | Derrick Rose | 1842 | 2010-11 |
| 50 | Jameer Nelson | 1842 | 2009-10 |

### Top 20 of 1985-86

| # | Player | End rating |
|---|---|---|
| 1 | Larry Bird | 1979 |
| 2 | Kevin McHale | 1860 |
| 3 | Magic Johnson | 1843 |
| 4 | Robert Parish | 1820 |
| 5 | Hakeem Olajuwon | 1814 |
| 6 | Danny Ainge | 1791 |
| 7 | Bill Walton | 1790 |
| 8 | Dennis Johnson | 1789 |
| 9 | Charles Barkley | 1748 |
| 10 | Kareem Abdul-Jabbar | 1748 |
| 11 | Scott Wedman | 1717 |
| 12 | Sidney Moncrief | 1709 |
| 13 | Ralph Sampson | 1709 |
| 14 | Terry Cummings | 1701 |
| 15 | Dominique Wilkins | 1696 |
| 16 | Paul Pressey | 1680 |
| 17 | Larry Spriggs | 1679 |
| 18 | Alton Lister | 1675 |
| 19 | Kurt Rambis | 1673 |
| 20 | Jerry Sichting | 1672 |

### Top 20 of 1995-96

| # | Player | End rating |
|---|---|---|
| 1 | Michael Jordan | 2001 |
| 2 | Scottie Pippen | 1930 |
| 3 | Karl Malone | 1908 |
| 4 | Toni Kukoc | 1898 |
| 5 | Dennis Rodman | 1852 |
| 6 | Ron Harper | 1843 |
| 7 | John Stockton | 1816 |
| 8 | Shawn Kemp | 1800 |
| 9 | Steve Kerr | 1798 |
| 10 | Jeff Hornacek | 1798 |
| 11 | Shaquille O'Neal | 1796 |
| 12 | Gary Payton | 1786 |
| 13 | David Robinson | 1783 |
| 14 | Anfernee Hardaway | 1765 |
| 15 | Luc Longley | 1762 |
| 16 | Horace Grant | 1742 |
| 17 | Bryon Russell | 1740 |
| 18 | Jud Buechler | 1739 |
| 19 | Nate McMillan | 1730 |
| 20 | Magic Johnson | 1726 |

### Top 20 of 2005-06

| # | Player | End rating |
|---|---|---|
| 1 | Dirk Nowitzki | 1852 |
| 2 | Dwyane Wade | 1828 |
| 3 | Tim Duncan | 1806 |
| 4 | Manu Ginobili | 1768 |
| 5 | Shaquille O'Neal | 1761 |
| 6 | Josh Howard | 1757 |
| 7 | Steve Nash | 1736 |
| 8 | Shawn Marion | 1717 |
| 9 | Jason Terry | 1716 |
| 10 | Elton Brand | 1700 |
| 11 | Tony Parker | 1698 |
| 12 | Chauncey Billups | 1691 |
| 13 | Erick Dampier | 1687 |
| 14 | Robert Horry | 1686 |
| 15 | Brent Barry | 1686 |
| 16 | LeBron James | 1685 |
| 17 | Devin Harris | 1682 |
| 18 | Vince Carter | 1678 |
| 19 | Jerry Stackhouse | 1676 |
| 20 | Beno Udrih | 1674 |

### Top 20 of 2015-16

| # | Player | End rating |
|---|---|---|
| 1 | LeBron James | 1986 |
| 2 | Russell Westbrook | 1950 |
| 3 | Kawhi Leonard | 1890 |
| 4 | Stephen Curry | 1884 |
| 5 | Kevin Durant | 1880 |
| 6 | LaMarcus Aldridge | 1844 |
| 7 | Kyrie Irving | 1839 |
| 8 | Draymond Green | 1829 |
| 9 | Enes Freedom | 1824 |
| 10 | Chris Paul | 1823 |
| 11 | Kevin Love | 1801 |
| 12 | Marreese Speights | 1783 |
| 13 | Boban Marjanovic | 1775 |
| 14 | Andrew Bogut | 1774 |
| 15 | Festus Ezeli | 1772 |
| 16 | Klay Thompson | 1767 |
| 17 | Tim Duncan | 1767 |
| 18 | Tristan Thompson | 1766 |
| 19 | Manu Ginobili | 1754 |
| 20 | Boris Diaw | 1749 |

### Each season's top 3

| Season | 1 | 2 | 3 |
|---|---|---|---|
| 1979-80 | Kareem Abdul-Jabbar (1832) | Magic Johnson (1826) | Larry Bird (1758) |
| 1980-81 | Larry Bird (1810) | Julius Erving (1792) | Maurice Cheeks (1766) |
| 1981-82 | Magic Johnson (1800) | Julius Erving (1792) | Larry Bird (1779) |
| 1982-83 | Moses Malone (1877) | Julius Erving (1787) | Maurice Cheeks (1768) |
| 1983-84 | Larry Bird (1849) | Magic Johnson (1808) | Kareem Abdul-Jabbar (1769) |
| 1984-85 | Magic Johnson (1913) | Kareem Abdul-Jabbar (1877) | Larry Bird (1790) |
| 1985-86 | Larry Bird (1979) | Kevin McHale (1860) | Magic Johnson (1843) |
| 1986-87 | Magic Johnson (1956) | Michael Jordan (1800) | Isiah Thomas (1790) |
| 1987-88 | Magic Johnson (1794) | Isiah Thomas (1792) | John Stockton (1781) |
| 1988-89 | Magic Johnson (1871) | Kevin Johnson (1839) | Isiah Thomas (1799) |
| 1989-90 | Magic Johnson (1855) | Michael Jordan (1854) | David Robinson (1827) |
| 1990-91 | Michael Jordan (2017) | Scottie Pippen (1901) | Horace Grant (1811) |
| 1991-92 | Michael Jordan (1954) | Scottie Pippen (1879) | Clyde Drexler (1845) |
| 1992-93 | Michael Jordan (1911) | Charles Barkley (1807) | Hakeem Olajuwon (1797) |
| 1993-94 | Hakeem Olajuwon (1811) | David Robinson (1791) | Shaquille O'Neal (1789) |
| 1994-95 | Hakeem Olajuwon (1829) | David Robinson (1823) | Michael Jordan (1784) |
| 1995-96 | Michael Jordan (2001) | Scottie Pippen (1930) | Karl Malone (1908) |
| 1996-97 | Michael Jordan (1895) | Karl Malone (1874) | Shaquille O'Neal (1840) |
| 1997-98 | Michael Jordan (1893) | Karl Malone (1855) | Shaquille O'Neal (1848) |
| 1998-99 | David Robinson (1858) | Tim Duncan (1845) | Karl Malone (1738) |
| 1999-00 | Shaquille O'Neal (1858) | Tim Duncan (1770) | David Robinson (1759) |
| 2000-01 | Shaquille O'Neal (1980) | Kobe Bryant (1905) | Derek Fisher (1810) |
| 2001-02 | Shaquille O'Neal (1906) | Tim Duncan (1877) | Chris Webber (1827) |
| 2002-03 | Tim Duncan (1940) | Shaquille O'Neal (1822) | Chris Webber (1781) |
| 2003-04 | Tim Duncan (1858) | Ben Wallace (1792) | Kevin Garnett (1783) |
| 2004-05 | Tim Duncan (1863) | Steve Nash (1782) | Shaquille O'Neal (1781) |
| 2005-06 | Dirk Nowitzki (1852) | Dwyane Wade (1828) | Tim Duncan (1806) |
| 2006-07 | Tim Duncan (1881) | Manu Ginobili (1835) | Steve Nash (1816) |
| 2007-08 | Chris Paul (1856) | Kevin Garnett (1854) | Tim Duncan (1800) |
| 2008-09 | LeBron James (1971) | Kobe Bryant (1922) | Pau Gasol (1865) |
| 2009-10 | Dwight Howard (1858) | LeBron James (1827) | Kobe Bryant (1793) |
| 2010-11 | Dirk Nowitzki (1831) | LeBron James (1813) | Dwyane Wade (1812) |
| 2011-12 | LeBron James (1920) | Tim Duncan (1830) | Dwyane Wade (1821) |
| 2012-13 | LeBron James (1907) | Russell Westbrook (1890) | Kevin Durant (1836) |
| 2013-14 | Tim Duncan (1896) | Kawhi Leonard (1879) | Manu Ginobili (1852) |
| 2014-15 | Stephen Curry (1941) | LeBron James (1884) | Draymond Green (1830) |
| 2015-16 | LeBron James (1986) | Russell Westbrook (1950) | Kawhi Leonard (1890) |
| 2016-17 | Stephen Curry (2019) | Kevin Durant (2009) | LeBron James (1917) |
| 2017-18 | Stephen Curry (1978) | Kevin Durant (1920) | Chris Paul (1863) |
| 2018-19 | Giannis Antetokounmpo (1980) | James Harden (1930) | Kawhi Leonard (1887) |
