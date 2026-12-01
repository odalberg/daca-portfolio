# Nädal 1: SQL Basics - UrbanStyle'i andmete uurimine

<img width="3840" height="1432" alt="week1" src="https://github.com/user-attachments/assets/a38bc377-3328-4725-bf67-d6153ada8e4f" />

## 🔎 Skoop (Products tabel):
- Uurimine
- Dokumenteerimine
- Kokkuvõte teistele meeskonna liikmetele

## 📦 Products tabel:

| Väli | Andmetüüp |
|:-----|:----------|
| `product_id` | `int` |
| `product_name` | `varchar` |
| `category` | `varchar` |
| `subcategory` | `varchar` |
| `supplier` | `varchar` |
| `cost_price` | `numeric` |
| `retail_price` | `numeric` |
| `eco_certified` | `bool` |
| `created_at` | `date` |

## 💻 Päringud products tabeli uurimiseks:
```sql
-- Toodete koguarv
SELECT
   COUNT(*) AS toodete_arv
FROM
   products;
```

| toodete_arv |
| --- |
| 362 |

```sql
-- Hinnavahemikud
SELECT
  category,
  COUNT(*) as toodete_arv,
  MIN(retail_price) as min_hind,
  MAX(retail_price) as max_hind,
  ROUND(AVG(retail_price), 2) as keskmine_hind
FROM
  products
GROUP BY
  category
ORDER BY
  max_hind desc;
```

| category | toodete_arv | min_hind | max_hind | keskmine_hind |
| --- | --- | --- | --- | --- |
| jalanõusid | 73 | 58.49 | 434.08 | 214.10 |
| meeste_riided | 82 | 48.85 | 374.54 | 189.91 |
| naiste_riided | 70 | 32.93 | 351.33 | 192.58 |
| aksessuaarid | 67 | 13.53 | 231.13 | 125.71 |
| laste_riided | 70 | 22.70 | 168.82 | 85.30 |

```sql
-- Keskmine bruto kasumimarginaal tootekategooria kaupa
SELECT 
    category AS tootegrupp,
    ROUND(AVG(cost_price), 2) AS keskmine_ostuhind,
    ROUND(AVG(retail_price), 2) AS keskmine_müügihind,
    -- Keskmine brutomarginaal protsentides (%)
    ROUND (AVG((retail_price - cost_price) / retail_price * 100)::numeric)
    AS keskmine_marginaal_protsent
FROM products
WHERE retail_price > 0
GROUP BY category
ORDER BY keskmine_marginaal_protsent DESC;
```

| tootegrupp | keskmine_ostuhind | keskmine_müügihind | keskmine_marginaal_protsent |
| --- | --- | --- | --- |
| laste_riided | 56.94 | 85.30 | 33 |
| aksessuaarid | 81.09 | 125.71 | 33 |
| meeste_riided | 124.13 | 189.91 | 33 |
| jalanõusid | 144.53 | 214.10 | 32 |
| naiste_riided | 132.94 | 192.58 | 31 |

```sql
-- Kas on puuduvaid andmeid?
SELECT *
FROM products p
WHERE NOT (p IS NOT NULL) OR to_jsonb(p)::text LIKE '%""%';
```

| product_id | product_name | category | subcategory | supplier | cost_price | retail_price | eco_certified | created_at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1032 | Boheemlaslik seemisnahkne oxfordid | jalanõusid | kingad | Pärnu Kudumid OÜ | 132.11 | 198.42 |  | 2024-03-08 |
| 1051 | Soe merino villane topik | naiste_riided | pluusid | Balti Mood OÜ | 131.92 | 208.83 |  | 2023-04-28 |
| 1079 | Trendikas džersii pullover | naiste_riided | pusad | Leedu Linane UAB | 197.70 | 291.36 |  | 2022-07-19 |
| 1080 | Minimalistlik softshell chino püksid | laste_riided | püksid | Balti Mood OÜ | 35.75 | 51.50 |  | 2024-10-08 |
| 1090 | Moodne merino villane triiksärk | meeste_riided | särgid | Leedu Linane UAB | 197.07 | 281.19 |  | 2022-09-30 |
| 1103 | Elegantne siidine müts | aksessuaarid | mütsid | Eesti Nahk AS | 112.53 | 173.62 |  | 2023-02-06 |
| 1182 | Mugav džersii pusa | naiste_riided | pusad | Riia Stils SIA | 109.17 | 180.14 |  | 2023-02-28 |
| 1198 | Õhuline sünteetiline kõrge kontsaga kingad | jalanõusid | kontsad | Itaalia Moda SRL | 186.77 | 291.72 |  | 2023-06-23 |
| 1245 | Trendikas nahkne oxfordid | jalanõusid | kingad | Leedu Linane UAB | 154.84 | 228.81 |  | 2023-10-04 |
| 1250 | Sportlik linane jakk | naiste_riided | jakid | Vilma Design OÜ | 174.06 | 265.20 |  | 2024-12-08 |
| 1256 | Klassikaline puuvillane skaterkleit | naiste_riided | kleidid | Türgi Tekstil A.Ş. | 176.78 | 296.40 |  | 2020-07-28 |
| 1261 | Vintage nahkne tossud | jalanõusid | tossud | Riia Stils SIA | 305.72 | 179.95 |  | 2020-07-28 |
| 1265 | Soe flanellne chino püksid | meeste_riided | püksid | Leedu Linane UAB | 181.16 | 269.85 |  | 2023-02-02 |
| 1282 | Moodne villane kaelasall | aksessuaarid | sallid | Riia Stils SIA | 11.42 | 16.62 |  | 2020-12-23 |
| 1290 | Soe trikoo pühapäevakleit | laste_riided | kleidid | Riia Stils SIA | 72.64 | 105.23 |  | 2024-02-13 |
| 1328 | Õhuline goretex kingad | jalanõusid | kingad | Haapsalu Villased OÜ | 165.23 | 274.87 |  | 2022-05-19 |
| 1330 | Trendikas trikoo chino püksid | laste_riided | püksid | Riia Stils SIA | 106.54 | 167.23 |  | 2021-10-21 |
| 1342 | Klassikaline flanellne cargo püksid | meeste_riided | püksid | Itaalia Moda SRL | 131.66 | 208.11 |  | 2022-07-01 |

```sql
-- Kas on duplikaate?
SELECT 
    COUNT(*) AS tooteid_kokku,
    COUNT(DISTINCT product_name) AS unikaalseid_kirjeldusi,
    COUNT(*) - COUNT(DISTINCT product_name) AS duplikaatide_arv
FROM products;
```

| tooteid_kokku | unikaalseid_kirjeldusi | duplikaatide_arv |
| --- | --- | --- |
| 362 | 350 | 12 |

```sql
-- Mis read on duplikaadid?
SELECT product_id, product_name, category, retail_price
FROM products
WHERE product_name IN (
    SELECT product_name
    FROM products
    GROUP BY product_name
    HAVING COUNT(*) > 1
)
ORDER BY product_name, product_id;
```

| product_id | product_name | category | retail_price |
| --- | --- | --- | --- |
| 1047 | Elegantne keraamiline rahakott | aksessuaarid | 155.84 |
| 1356 | Elegantne keraamiline rahakott | aksessuaarid | 155.84 |
| 1291 | Kerge siidine nahkkindad | aksessuaarid | 219.83 |
| 1355 | Kerge siidine nahkkindad | aksessuaarid | 219.83 |
| 1345 | Klassikaline kashmiir pusa | naiste_riided | 225.81 |
| 1361 | Klassikaline kashmiir pusa | naiste_riided | 225.81 |
| 1062 | Luksuslik keraamiline elastne vöö | aksessuaarid | 149.55 |
| 1358 | Luksuslik keraamiline elastne vöö | aksessuaarid | 149.55 |
| 1042 | Luksuslik teksane polo särk | meeste_riided | 347.84 |
| 1362 | Luksuslik teksane polo särk | meeste_riided | 347.84 |
| 1212 | Minimalistlik kashmiir bleiser | naiste_riided | 185.46 |
| 1353 | Minimalistlik kashmiir bleiser | naiste_riided | 185.46 |
| 1201 | Moodne keraamiline sall | aksessuaarid | 147.16 |
| 1359 | Moodne keraamiline sall | aksessuaarid | 147.16 |
| 1160 | Moodne villane nahk sandaalid | jalanõusid | 368.67 |
| 1352 | Moodne villane nahk sandaalid | jalanõusid | 368.67 |
| 1159 | Praktiline trikoo sukkpüksid | laste_riided | 24.54 |
| 1354 | Praktiline trikoo sukkpüksid | laste_riided | 24.54 |
| 1326 | Stiilne orgaaniline pidžaama | laste_riided | 106.82 |
| 1360 | Stiilne orgaaniline pidžaama | laste_riided | 106.82 |
| 1236 | Stiilne puust müts | aksessuaarid | 205.89 |
| 1357 | Stiilne puust müts | aksessuaarid | 205.89 |
| 1261 | Vintage nahkne tossud | jalanõusid | 179.95 |
| 1351 | Vintage nahkne tossud | jalanõusid | 179.95 |

## 💡 Kokkuvõte:
Uurisin urbanstyle toodete tabelit, kokkuvõtvalt:
- Tooteid 362 -> pigem vähe
- Tootekategooriaid: 5
- Tooteid kategoorias: 67-82 -> üsna võrdne jaotus
- Tarnijaid: 15

Tootegruppide keskmine hinnaklass ei olnud väga madal kuid samas mitte ka kõrge nt. jalanõudel 214.10€. Võiks pakkuda mingil määral butiik tüüpi pood. 
Huvi pärast uurisin ka brutokasumi marginaale ja üle gruppide olid need väga sarnased ~33% aritmeetilise keskmise hinna järgi arvutades. 

Duplikaate tundus olevat 12 kirje jagu st. kattusid -> pigem vähe
- product_name
- category
- retail_price

See annab üsa suure kindluse duplikaatide õigsuses.

Üldiselt soovitaks tabelid korrastada duplikaatise osas, eco_certified veerus olid mõned NULL väärtused kuid hetkel seda kõige olulisemaks ei pea kuna andmed võivadki tootja poolelt puudu olla.

## 🤜🤛 Meeskonna töö:
Meeskonna andmemaastiku koostamise: [link](https://docs.google.com/presentation/d/1HGrAEDhiSVFO7SssiodFCCP5E2eAqCFLvKtMVqyCAdk/)
