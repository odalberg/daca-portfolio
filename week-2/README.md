# Nädal 2: SQL Cleaning - UrbanStyle'i andmete puhastamine

<img width="2688" height="1152" alt="week2" src="https://github.com/user-attachments/assets/f1a05823-d3bd-4a65-8e64-a420ed867ef1" />

## 🔎 Skoop (Sales tabel):
- Uurimine
- Dokumenteerimine
- Kokkuvõte teistele meeskonna liikmetele

## 🛒 Sales tabel

| Väli | Andmetüüp |
|:-----|:----------|
| `id` | `int4` |
| `sale_id` | `int4` |
| `invoice_id` | `varchar` |
| `sale_date` | `timestamp` |
| `customer_id` | `int4` |
| `product_id` | `int4` |
| `quantity` | `int4` |
| `unit_price` | `numeric` |
| `total_price` | `numeric` |
| `channel` | `varchar` |
| `store_location` | `varchar` |
| `payment_method` | `varchar` |

## 💻 Päringud sales tabeli puhastamiseks:

```sql
-- Test koopia sales tabelist
CREATE TABLE sales_test AS SELECT * FROM sales;
ALTER TABLE sales_test ADD COLUMN IF NOT EXISTS id SERIAL;
SELECT COUNT(*) AS ridade_arv FROM sales_test;
```

```sql
-- Leia duplikaadid — millised tellimused (arved) korduvad?
SELECT invoice_id, COUNT(*) AS koopiate_arv
FROM sales_test
GROUP BY invoice_id
HAVING COUNT(*) > 1
ORDER BY koopiate_arv DESC;
```

```sql
-- Loe kokku duplikaatsete ridade arv:
SELECT
    COUNT(*) AS duplikaadid,
    ROUND(SUM(total_price)::numeric, 2) AS rahaline_vaartus_€
    --SUM(quantity) AS duplikaatide_toodete_arv
FROM sales_test
WHERE id NOT IN (
    SELECT MIN(id)
    FROM sales_test
    GROUP BY invoice_id
);
```

| duplikaadid | rahaline_vaartus_€ |
| --- | --- |
| 5116 | 1465053.29 |

```sql
-- Leia NULL väärtused olulistes väljades:
SELECT
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS null_customer_id,
    COUNT(*) FILTER (WHERE sale_date IS NULL) AS null_sale_date,
    COUNT(*) FILTER (WHERE total_price IS NULL) AS null_total_price
FROM sales_test;
```

| null_customer_id | null_sale_date | null_total_price |
| --- | --- | --- |
| 1487 | 0 | 0 |

```sql
-- Kontrolli kuupäevade formaati — kas on tuleviku kuupäevi?
SELECT COUNT(*) AS tuleviku_kuupaevad
FROM sales_test
WHERE sale_date > CURRENT_DATE
   OR sale_date < DATE '2020-01-01';   -- UrbanStyle.ltd asutati 2020
```

| tuleviku_kuupaevad |
| --- |
| 0 |

```sql
SELECT 
    -- 1. State BEFORE cleaning (entire table)
    COUNT(*) AS ridade_arv,
    ROUND(SUM(total_price)::numeric, 2) AS kaive_€,
    
    -- 2. Duplicate rows to be removed
    COUNT(*) FILTER (
        WHERE id NOT IN (SELECT MIN(id) FROM sales_test GROUP BY invoice_id)
    ) AS duplikaadid,
    ROUND(SUM(total_price) FILTER (
        WHERE id NOT IN (SELECT MIN(id) FROM sales_test GROUP BY invoice_id)
    )::numeric, 2) AS duplikaatid_€,
    
    -- 3. Expected state AFTER cleaning
    COUNT(*) FILTER (
        WHERE id IN (SELECT MIN(id) FROM sales_test GROUP BY invoice_id)
    ) AS korrektsed_read,
    ROUND(SUM(total_price) FILTER (
        WHERE id IN (SELECT MIN(id) FROM sales_test GROUP BY invoice_id)
    )::numeric, 2) AS korrektne_kaive_eur
FROM sales_test;
```

| ridade_arv | kaive_€ | duplikaadid | duplikaatid_€ | korrektsed_read | korrektne_kaive_eur |
| --- | --- | --- | --- | --- | --- |
| 15234 | 4374231.27 | 5116 | 1465053.29 | 10118 | 2909177.98 |

<img width="433" height="222" alt="Screenshot 2026-12-01 at 23 22 37" src="https://github.com/user-attachments/assets/672cff45-1909-4d2a-b9b5-d6f99258518f" />

## 💡 Kokkuvõte:

Kokku müügiridu: **15234**

Suurim murekoht on korduvad invoice_id väärtused: **5116** (~ 33% duplikaat ridu)

- Käive enne duplikaate **4.37M**
- Käive peale duplikaate **2.91M**

Esimesena peaks parandama duplikaatsed müügid + välja selgitama põhjuse

## 🤜🤛 Meeskonna töö:
Meeskonna andmemaastiku koostamise: [link](https://docs.google.com/presentation/d/1KLkaYuwko2yy58YdiDL68FGD8HyQZnQIM5oZ-6emxQQ/)

