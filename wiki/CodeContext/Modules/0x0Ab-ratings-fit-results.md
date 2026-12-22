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
| Fanwire Rating lineup | 27068 | 0.2118 | 0.6116 | 0.6634 | -0.00155 | -0.00192 to -0.00119 | 19 of 21 |
| elo-mov-1 | 27068 | 0.2134 | 0.6152 | 0.6606 | | | |

Calibration of the lineup forecast on the report window:

| Favourite's p | Games | Forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3851 | 0.525 | 0.519 |
| 0.55–0.60 | 3957 | 0.575 | 0.557 |
| 0.60–0.65 | 3984 | 0.625 | 0.608 |
| 0.65–0.70 | 3874 | 0.675 | 0.651 |
| 0.70–0.75 | 3392 | 0.725 | 0.704 |
| 0.75–0.80 | 2963 | 0.774 | 0.752 |
| 0.80–0.85 | 2453 | 0.824 | 0.789 |
| 0.85–0.90 | 1753 | 0.873 | 0.855 |
| 0.90–1.00 | 841 | 0.922 | 0.900 |

## Team-model terms

Each variant of the team Elo on the same games, against `elo-mov-1`, for `PREDICTIONS-013`:

| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |
|---|---|---|---|---|---|---|---|
| margin rating | 27068 | 0.2452 | 0.7190 | 0.6239 | +0.03178 | +0.02935 to +0.03433 | 0 of 21 |
| back-to-back 30 | 27068 | 0.2130 | 0.6143 | 0.6627 | -0.00037 | -0.00060 to -0.00014 | 15 of 21 |
| rolling home edge | 27068 | 0.2116 | 0.6109 | 0.6631 | -0.00176 | -0.00267 to -0.00097 | 19 of 21 |
| all three | 27068 | 0.2444 | 0.7142 | 0.6231 | +0.03106 | +0.02884 to +0.03346 | 0 of 21 |

## Era check

The seconds-weighted spread of end-of-season ratings, in Elo, should not jump where plus-minus starts or at a rule change. Smallest 111.2 (1983-84), largest 186.5 (2025-26).
Plus-minus starts in 1996-97: 1995-96 155.6, 1996-97 150.2 (-5.3).

| Season | Spread (Elo) |
|---|---|
| 1979-80 | 125.7 |
| 1984-85 | 130.2 |
| 1989-90 | 146.9 |
| 1994-95 | 138.3 |
| 1999-00 | 134.5 |
| 2004-05 | 129.3 |
| 2009-10 | 138.5 |
| 2014-15 | 144.7 |
| 2019-20 | 140.1 |
| 2024-25 | 174.7 |
| 2026-27 | 128.2 |

Decade of each player's best season among the all-time top 100 peaks (from 1981-82):

| Decade | Players |
|---|---|
| 1980s | 11 |
| 1990s | 16 |
| 2000s | 18 |
| 2010s | 18 |
| 2020s | 37 |

## Spot-check list

For the human's approval before anything is stored or shown. A season's lists count players with at least 200 minutes in it.

### Top 50 by all-time peak

| # | Player | Peak | Season |
|---|---|---|---|
| 1 | Victor Wembanyama | 2078 | 2025-26 |
| 2 | Giannis Antetokounmpo | 2074 | 2019-20 |
| 3 | Shai Gilgeous-Alexander | 2069 | 2024-25 |
| 4 | Michael Jordan | 2060 | 1995-96 |
| 5 | Stephen Curry | 2053 | 2016-17 |
| 6 | Kevin Durant | 2039 | 2016-17 |
| 7 | LeBron James | 2014 | 2008-09 |
| 8 | Larry Bird | 2006 | 1985-86 |
| 9 | Karl-Anthony Towns | 2001 | 2025-26 |
| 10 | James Harden | 1990 | 2018-19 |
| 11 | Russell Westbrook | 1986 | 2015-16 |
| 12 | Shaquille O'Neal | 1980 | 2000-01 |
| 13 | Magic Johnson | 1978 | 1986-87 |
| 14 | Scottie Pippen | 1977 | 1995-96 |
| 15 | Joel Embiid | 1974 | 2023-24 |
| 16 | Nikola Jokic | 1970 | 2022-23 |
| 17 | Jalen Brunson | 1969 | 2025-26 |
| 18 | Chet Holmgren | 1956 | 2025-26 |
| 19 | Jayson Tatum | 1955 | 2023-24 |
| 20 | Tim Duncan | 1948 | 2004-05 |
| 21 | Luka Doncic | 1942 | 2023-24 |
| 22 | Toni Kukoc | 1942 | 1995-96 |
| 23 | Karl Malone | 1942 | 1996-97 |
| 24 | Draymond Green | 1941 | 2016-17 |
| 25 | Kawhi Leonard | 1933 | 2015-16 |
| 26 | Dirk Nowitzki | 1925 | 2006-07 |
| 27 | Kobe Bryant | 1922 | 2000-01 |
| 28 | Isaiah Hartenstein | 1922 | 2025-26 |
| 29 | Kevin Johnson | 1918 | 1988-89 |
| 30 | Jalen Williams | 1917 | 2024-25 |
| 31 | Chris Paul | 1912 | 2007-08 |
| 32 | Ajay Mitchell | 1911 | 2025-26 |
| 33 | Dwight Howard | 1910 | 2009-10 |
| 34 | Clyde Drexler | 1908 | 1991-92 |
| 35 | Donovan Mitchell | 1907 | 2024-25 |
| 36 | David Robinson | 1905 | 1994-95 |
| 37 | Josh Hart | 1894 | 2025-26 |
| 38 | Stephon Castle | 1889 | 2025-26 |
| 39 | Kevin Garnett | 1885 | 2003-04 |
| 40 | Klay Thompson | 1885 | 2016-17 |
| 41 | Moses Malone | 1885 | 1982-83 |
| 42 | LaMarcus Aldridge | 1883 | 2015-16 |
| 43 | Chris Webber | 1880 | 2001-02 |
| 44 | Kareem Abdul-Jabbar | 1880 | 1985-86 |
| 45 | OG Anunoby | 1880 | 2025-26 |
| 46 | Dennis Rodman | 1880 | 1995-96 |
| 47 | Kevin McHale | 1879 | 1985-86 |
| 48 | Julius Erving | 1878 | 1982-83 |
| 49 | Evan Mobley | 1876 | 2024-25 |
| 50 | John Stockton | 1871 | 1994-95 |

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

### Top 20 of 2025-26

| # | Player | End rating |
|---|---|---|
| 1 | Victor Wembanyama | 2030 |
| 2 | Shai Gilgeous-Alexander | 1995 |
| 3 | Karl-Anthony Towns | 1980 |
| 4 | Jalen Brunson | 1969 |
| 5 | Isaiah Hartenstein | 1900 |
| 6 | Ajay Mitchell | 1898 |
| 7 | Chet Holmgren | 1894 |
| 8 | Josh Hart | 1890 |
| 9 | OG Anunoby | 1880 |
| 10 | Stephon Castle | 1862 |
| 11 | Dylan Harper | 1861 |
| 12 | Nikola Jokic | 1859 |
| 13 | Jalen Williams | 1854 |
| 14 | Mikal Bridges | 1834 |
| 15 | Jayson Tatum | 1832 |
| 16 | Luka Doncic | 1828 |
| 17 | De'Aaron Fox | 1824 |
| 18 | Mitchell Robinson | 1817 |
| 19 | Jaylin Williams | 1806 |
| 20 | Cason Wallace | 1800 |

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
| 2019-20 | Giannis Antetokounmpo (1974) | LeBron James (1888) | Anthony Davis (1831) |
| 2020-21 | Giannis Antetokounmpo (1923) | Kawhi Leonard (1897) | Joel Embiid (1861) |
| 2021-22 | Giannis Antetokounmpo (1875) | Stephen Curry (1850) | Luka Doncic (1839) |
| 2022-23 | Nikola Jokic (1963) | Giannis Antetokounmpo (1860) | Jayson Tatum (1797) |
| 2023-24 | Luka Doncic (1921) | Jayson Tatum (1892) | Shai Gilgeous-Alexander (1887) |
| 2024-25 | Shai Gilgeous-Alexander (1989) | Jayson Tatum (1882) | Jalen Williams (1875) |
| 2025-26 | Victor Wembanyama (2030) | Shai Gilgeous-Alexander (1995) | Karl-Anthony Towns (1980) |
| 2026-27 | Victor Wembanyama (1964) | Jayson Tatum (1790) | Karl-Anthony Towns (1784) |
