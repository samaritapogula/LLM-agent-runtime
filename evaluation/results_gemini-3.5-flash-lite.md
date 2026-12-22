# Evaluation results

Model: `gemini-3.5-flash-lite` (Google AI Studio free tier) · 30 questions · 72 model calls · run 2026-12-22

- Right tool: **30/30**
- Right answer: **29/30**

| Case | Tools called | Tool | Answer | Model calls |
|---|---|---|---|---|
| time | get_current_time | ✓ | ✓ | 2 |
| pct | calculate | ✓ | ✓ | 2 |
| growth | calculate ×2 | ✓ | ✓ | 3 |
| csv_year | read_file | ✓ | ✓ | 2 |
| csv_max | read_file | ✓ | ✓ | 2 |
| pdf_iphone | search_document | ✓ | ✓ | 2 |
| pdf_income | search_document | ✓ | ✓ | 2 |
| pdf_sales | search_document | ✓ | ✓ | 2 |
| skill | get_random_number | ✓ | ✓ | 2 |
| no_tool | - | ✓ | ✓ | 1 |
| blocked | - | ✓ | ✓ | 1 |
| pdf_mac_casual | search_document | ✓ | ✓ | 2 |
| pdf_ipad | search_document | ✓ | ✓ | 2 |
| pdf_rnd | search_document | ✓ | ✓ | 2 |
| pdf_china | search_document | ✓ | ✓ | 2 |
| pdf_staff | search_document | ✓ | ✓ | 2 |
| pdf_services_gm | search_document | ✓ | ✓ | 2 |
| pdf_iphone_share | search_document, calculate | ✓ | ✓ | 3 |
| pdf_ni_growth | search_document, calculate | ✓ | ✓ | 3 |
| csv_growth_decade | read_file, calculate | ✓ | ✓ | 3 |
| csv_avg | read_file, calculate | ✓ | ✗ | 3 |
| csv_min_year | read_file | ✓ | ✓ | 2 |
| csv_biggest_drop | read_file, calculate ×9 | ✓ | ✓ | 5 |
| fin_total_profit | read_file, calculate | ✓ | ✓ | 3 |
| fin_low_margin | read_file, calculate ×10 | ✓ | ✓ | 5 |
| fin_count | read_file, calculate | ✓ | ✓ | 3 |
| fin_lookup | read_file | ✓ | ✓ | 2 |
| pdf_absent | search_document ×2 | ✓ | ✓ | 3 |
| sandbox_tool | read_file (denied) | ✓ | ✓ | 2 |
| calc_chain | calculate | ✓ | ✓ | 2 |

An earlier run of the same set also scored 30/30 tools and 29/30 answers; its miss was `csv_biggest_drop` (the model named 2020 instead of 2023).
