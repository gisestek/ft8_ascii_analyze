# FT8 ASCII Analyzer

Simple Python 3 tool to analyze **WSJT-X ALL.TXT** logs.  
Outputs plain-text summaries directly to terminal, no extra libraries needed.

## Features
- path to ALL.TXT in config.ini -file
- Per-band summary: spots, unique calls, median/mean/max distance  
- Distance histograms (configurable distance bins)  
- Optional hourly histogram (UTC 00–23, cumulative, scaled bars)  
- Optional ASCII polar histogram (bearing distribution, optional)  
