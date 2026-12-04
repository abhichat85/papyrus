# Benchmark results

| | papyrus 0.1.0 | markitdown 0.1.5 | docling 2.156.0 |
|---|---:|---:|---:|
| converted (of 35 real documents) | 35 | 35 | 31 |
| text recall | 95% | 96% | 94% |
| heading recall | 94% | 62% | 100% |
| table cell recall | 87% | 94% | 96% |
| median seconds | 0.01 | 0.29 | 0.21 |

## By format

**pdf** (7 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 97% | 90% | 86% |
| heading recall | 100% | 0% | 100% |
| table cell recall | — | — | — |
| converted | 7/7 | 7/7 | 7/7 |

**docx** (9 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 100% | 100% | 100% |
| heading recall | 100% | 50% | 100% |
| table cell recall | 100% | 98% | 98% |
| converted | 9/9 | 9/9 | 9/9 |

**pptx** (7 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 97% | 100% | 96% |
| heading recall | 100% | 100% | 100% |
| table cell recall | 96% | 96% | 96% |
| converted | 7/7 | 7/7 | 5/7 |

**xlsx** (8 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 84% | 91% | 90% |
| heading recall | — | — | — |
| table cell recall | 82% | 96% | 98% |
| converted | 8/8 | 8/8 | 7/8 |

**html** (2 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 96% | 100% | 99% |
| heading recall | 65% | 100% | 99% |
| table cell recall | 56% | 60% | 67% |
| converted | 2/2 | 2/2 | 2/2 |

**other** (2 documents)

| | papyrus | markitdown | docling |
|---|---:|---:|---:|
| text recall | 100% | 100% | 100% |
| heading recall | 100% | 100% | — |
| table cell recall | 100% | 100% | 100% |
| converted | 2/2 | 2/2 | 1/2 |

## Every document

| document | papyrus | markitdown | docling |
|---|---|---|---|
| 51187.pptx | 0 tbl · 0.0s | 0 tbl · 0.1s | 0 tbl · 0.2s |
| AverageTaxRates.xlsx | text 36% · cells 99% · 9 tbl · 0.1s | text 80% · cells 99% · 3 tbl · 0.4s | text 36% · cells 98% · 16 tbl · 0.2s |
| Bug51170.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.4s | text 100% · 0 tbl · 2.1s |
| DataTableCities.xlsx | text 97% · cells 100% · 4 tbl · 0.0s | text 97% · cells 100% · 3 tbl · 0.1s | text 100% · cells 100% · 9 tbl · 0.0s |
| Excel_file_with_trash_item.xlsx | text 80% · cells 88% · 1 tbl · 0.0s | text 80% · cells 88% · 1 tbl · 0.8s | text 100% · cells 100% · 1 tbl · 0.4s |
| IllustrativeCases.docx | text 100% · h 100% · cells 100% · 8 tbl · 0.0s | text 100% · h 0% · cells 100% · 8 tbl · 1.0s | text 100% · h 100% · cells 100% · 8 tbl · 0.3s |
| MultipleBodyBug.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.2s | text 100% · 0 tbl · 0.0s |
| NumberFormatTests.xlsx | text 100% · cells 88% · 11 tbl · 0.0s | text 84% · cells 86% · 2 tbl · 0.4s | text 100% · cells 88% · 11 tbl · 0.1s |
| RepeatingRowsCols.xlsx | text 100% · cells 100% · 4 tbl · 0.0s | text 100% · cells 100% · 4 tbl · 0.1s | text 100% · cells 100% · 4 tbl · 0.0s |
| SampleShow.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.1s | text 100% · h 100% · 0 tbl · 0.0s |
| SmartArt.pptx | 0 tbl · 0.0s | 0 tbl · 0.1s | ✗ empty output |
| WithChartSheet.xlsx | text 75% · cells 100% · 6 tbl · 0.0s | text 95% · cells 100% · 6 tbl · 0.2s | text 95% · cells 100% · 7 tbl · 0.1s |
| attention.pdf | text 99% · h 100% · 4 tbl · 2.7s | text 96% · h 0% · 0 tbl · 14.3s | text 94% · h 100% · 4 tbl · 225.4s |
| bar-chart.pptx | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.8s | text 100% · h 100% · 1 tbl · 0.1s |
| bert.pdf | text 99% · 6 tbl · 3.1s | text 67% · 134 tbl · 7.2s | text 97% · 8 tbl · 19.6s |
| bib-chernigovka.netdo.ru_download_docs_17459.doc | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 8.8s | text 100% · cells 100% · 1 tbl · 0.4s |
| bug58144-headers-footers-2007.pptx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.3s | text 83% · h 100% · 0 tbl · 0.0s |
| chartex.docx | text 100% · 4 tbl · 0.0s | text 100% · 0 tbl · 0.1s | text 100% · 4 tbl · 0.0s |
| clusterfuzz-testcase-minimized-POIXSLFFuzzer-547 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  |
| clusterfuzz-testcase-minimized-POIXWPFFuzzer-612 | ✗ ParseError: Could not open archive: Bad  | ✗ FileConversionException: File conversion | ✗ ConversionError: Conversion failed for:  |
| commentTest.xlsx | text 100% · cells 0% · 0 tbl · 0.0s | text 100% · cells 100% · 1 tbl · 0.3s | text 100% · cells 100% · 2 tbl · 0.0s |
| fomc-projections.pdf | text 91% · 2 tbl · 2.1s | text 75% · 0 tbl · 7.9s | text 63% · 2 tbl · 41.1s |
| form_footnotes.docx | text 100% · h 100% · cells 100% · 6 tbl · 0.0s | text 100% · h 50% · cells 93% · 6 tbl · 1.8s | text 100% · h 100% · cells 93% · 5 tbl · 0.2s |
| gdp.csv | text 100% · cells 100% · 1 tbl · 0.1s | text 100% · cells 100% · 1 tbl · 0.3s | text 100% · cells 100% · 1 tbl · 1.3s |
| gpt3.pdf | text 100% · h 100% · 51 tbl · 18.7s | text 99% · h 0% · 0 tbl · 22.5s | text 97% · h 100% · 51 tbl · 289.8s |
| heading123.docx | text 100% · h 100% · 0 tbl · 0.0s | text 100% · h 100% · 0 tbl · 0.3s | text 100% · h 100% · 0 tbl · 0.0s |
| irs-f1040.pdf | text 94% · 1 tbl · 1.8s | text 99% · 15 tbl · 1.1s | text 53% · 0 tbl · 27.8s |
| irs-fw4.pdf | text 100% · 7 tbl · 2.5s | text 100% · 0 tbl · 10.5s | text 99% · 3 tbl · 36.8s |
| irs-p15.pdf | text 99% · h 100% · 15 tbl · 12.2s | text 98% · h 0% · 0 tbl · 65.4s | text 100% · h 100% · 16 tbl · 99.6s |
| issue_51265_2.docx | 0 tbl · 0.0s | 0 tbl · 0.3s | 0 tbl · 0.2s |
| npe.xlsx | 0 tbl · 0.0s | 2 tbl · 0.1s | ✗ empty output |
| numpy-types.ipynb | text 100% · h 100% · 1 tbl · 0.0s | text 100% · h 100% · 1 tbl · 0.0s | ✗ ConversionError: Conversion failed for:  |
| python-csv-docs.html | text 94% · h 38% · 0 tbl · 0.1s | text 100% · h 100% · 2 tbl · 0.2s | text 99% · h 100% · 0 tbl · 0.3s |
| sample_pptx_grouping_issues.pptx | 0 tbl · 0.0s | 0 tbl · 0.1s | ✗ empty output |
| table_test2.pptx | text 89% · cells 96% · 1 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s | text 100% · cells 96% · 2 tbl · 0.0s |
| testComment.docx | text 100% · 0 tbl · 0.0s | text 100% · 0 tbl · 0.1s | text 100% · 0 tbl · 0.0s |
| wikipedia-pdf.html | text 98% · h 92% · cells 56% · 6 tbl · 0.1s | text 100% · h 100% · cells 60% · 6 tbl · 0.7s | text 99% · h 97% · cells 67% · 6 tbl · 0.8s |
