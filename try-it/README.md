# Try it yourself: 5 ready-made tests

Five small weddings to check the app by hand, about 2 minutes each. Three are handwriting-style notebook
photos and two are CSV files. All names are made up.

Each test has **5 rules that work** (paste them together) and **5 rules that are impossible** (try them one at a time),
so you can see the app both seat people and refuse clearly.

**Live app:** https://winterhacks.sumitksr.xyz

| Test | Input | Guests | Tables | Seats per table | Warm tables | Draughty tables | Every nth table is accessible |
|---|---|---|---|---|---|---|---|
| [1. Ananya & Rohit](#test-1) | Handwritten photo: [`1-ananya-rohit.jpg`](1-ananya-rohit.jpg) | 20 | 4 | 8 | 2 | 1 | 4 |
| [2. Simran & Harpreet](#test-2) | Handwritten photo: [`2-simran-harpreet.jpg`](2-simran-harpreet.jpg) | 20 | 3 | 10 | 1 | 1 | 3 |
| [3. Meenakshi & Arvind](#test-3) | Handwritten photo: [`3-meenakshi-arvind.jpg`](3-meenakshi-arvind.jpg) | 18 | 5 | 8 | 2 | 1 | 5 |
| [4. Fatima & Imran](#test-4) | CSV: [`4-fatima-imran.csv`](4-fatima-imran.csv) | 30 | 5 | 8 | 2 | 1 | 5 |
| [5. Riya & Aditya](#test-5) | CSV: [`5-riya-aditya.csv`](5-riya-aditya.csv) | 60 | 10 | 8 | 3 | 2 | 10 |

## How to run a test

1. **01 Guests:** download the test's file (open it on GitHub, then the download button) and upload it in the app. Check the guest count.
2. **02 Tables:** type the five numbers from the test.
3. **03 Rules, passing:** clear the box, paste the 5 passing rules, click **Understand my wishes**, then **Create seating plan**.
4. **03 Rules, failing:** go back to Rules, clear the box, paste **one** failing rule, click **Understand my wishes**, then **Create seating plan**.
   You should see **No plan fits these rules** with the reason.

**Create seating plan** stays locked after you change the text, until you click **Understand my wishes**.
Every plan that works is kept as a draft, so you can compare them on the plan page.
The AI reads the photos and wishes, so check the rule cards before you create a plan.

---

<a id="test-1"></a>
## Test 1: Ananya & Rohit (handwritten photo)

### 01 Guests

Upload [`1-ananya-rohit.jpg`](1-ananya-rohit.jpg). Expected: **20 guests**.

<img src="1-ananya-rohit.jpg" width="420" alt="Handwritten guest list for Ananya & Rohit">

### 02 Tables

| Field | Type this |
|---|---|
| Tables | 4 |
| Seats per table | 8 |
| Warm tables | 2 |
| Draughty tables | 1 |
| Every nth table is accessible | 4 |

### 03 Rules: 5 that pass (paste all together)

```text
Pinky aunty ko Dadi ke saath bithana
Sameer aur Ishaan ko alag rakhna
Farah should sit with Tanya
Keep Gopal Uncle away from Vikram Khanna
Kunal aur Amit Bose ek hi table pe baithenge
```

Expected: 5 rule cards, then a plan with **20 guests seated**, **0 rules broken** and 3/3 elders at warm tables.

### 03 Rules: 5 that fail (paste one at a time)

**Fail 1:** 9 people at one table, but a table has 8 seats.

```text
Dadi, Vikram, Pooja, Kunal, Nanaji, Suresh, Amit, Mitali aur Tanya sab ek hi table pe baithenge
```

> The rule 'together: Dadi, Vikram Khanna, Pooja, Kunal Khanna and 5 more' puts 9 people at one table, but the biggest table has 8 seats. Remove some names or make tables bigger.

**Fail 2:** 5 people at 5 different tables, but there are only 4 tables.

```text
Sameer, Tanya, Ishaan, Farah and Gopal Uncle must all be at different tables
```

> The rule 'apart: Sameer, Tanya, Ishaan, Farah, Gopal Uncle' needs 5 different tables, but there are only 4.

**Fail 3:** Mitali is in both groups, so all 9 people need one table of 8.

```text
Vikram, Pooja, Kunal, Amit and Mitali sit together. Mitali, Tanya, Ishaan, Farah and Sameer sit together
```

> Your 'together' wishes link 9 people (Vikram Khanna, Pooja, Kunal Khanna, Amit Bose and 5 more) to one table, but the biggest table has 8 seats.

**Fail 4:** a chain: the first two wishes put Sameer and Farah at one table.

```text
Sameer sits with Ishaan. Ishaan sits with Farah. Keep Sameer away from Farah
```

> Sameer and Farah must be apart, but your 'together' wishes link them to the same table. Remove one of the two wishes.

**Fail 5:** both use wheelchairs, and only Table 1 is accessible.

```text
Dadi aur Dadu ko alag table pe bithana
```

> The rule 'apart: Dadi, Dadu Bose' cannot be met: Dadi, Dadu Bose use wheelchairs, but there is only 1 accessible table.

---

<a id="test-2"></a>
## Test 2: Simran & Harpreet (handwritten photo)

### 01 Guests

Upload [`2-simran-harpreet.jpg`](2-simran-harpreet.jpg). Expected: **20 guests**.

<img src="2-simran-harpreet.jpg" width="420" alt="Handwritten guest list for Simran & Harpreet">

### 02 Tables

| Field | Type this |
|---|---|
| Tables | 3 |
| Seats per table | 10 |
| Warm tables | 1 |
| Draughty tables | 1 |
| Every nth table is accessible | 3 |

### 03 Rules: 5 that pass (paste all together)

```text
Lovely aunty ko Naniji Sandhu ke saath bithana
Vicky Uncle aur Rajan Arora ko door rakhna
Nikita and Tara want to sit together
Keep Aman away from Rohan
Jasleen should sit with Nikita
```

Expected: 5 rule cards, then a plan with **20 guests seated**, **0 rules broken** and 2/2 elders at warm tables.

### 03 Rules: 5 that fail (paste one at a time)

**Fail 1:** 11 people at one table, but a table has 10 seats.

```text
Dadaji Gill, Balwinder, Manjeet, Jasleen, Naniji Sandhu, Gurpreet, Rajan, Neelam, Aman, Nikita aur Tara sab ek table pe baithenge
```

> The rule 'together: Dadaji Gill, Balwinder Gill, Manjeet, Jasleen Gill and 7 more' puts 11 people at one table, but the biggest table has 10 seats. Remove some names or make tables bigger.

**Fail 2:** 4 people at 4 different tables, but there are only 3 tables.

```text
Aman, Nikita, Rohan and Tara must all be at different tables
```

> The rule 'apart: Aman, Nikita, Rohan, Tara' needs 4 different tables, but there are only 3.

**Fail 3:** Neelam is in both groups, so all 11 people need one table of 10.

```text
Dadaji Gill, Balwinder, Manjeet, Jasleen, Rajan and Neelam sit together. Neelam, Aman, Nikita, Rohan, Tara and Vicky Uncle sit together
```

> Your 'together' wishes link 11 people (Dadaji Gill, Balwinder Gill, Manjeet, Jasleen Gill and 7 more) to one table, but the biggest table has 10 seats.

**Fail 4:** a chain: the first two wishes put Aman and Vicky Uncle at one table.

```text
Aman sits with Nikita. Nikita sits with Vicky Uncle. Keep Aman away from Vicky Uncle
```

> Aman and Vicky Uncle must be apart, but your 'together' wishes link them to the same table. Remove one of the two wishes.

**Fail 5:** both use wheelchairs, and only Table 1 is accessible.

```text
Dadaji Gill aur Naniji Sandhu ko alag table pe bithana
```

> The rule 'apart: Dadaji Gill, Naniji Sandhu' cannot be met: Dadaji Gill, Naniji Sandhu use wheelchairs, but there is only 1 accessible table.

---

<a id="test-3"></a>
## Test 3: Meenakshi & Arvind (handwritten photo)

### 01 Guests

Upload [`3-meenakshi-arvind.jpg`](3-meenakshi-arvind.jpg). Expected: **18 guests**.

<img src="3-meenakshi-arvind.jpg" width="420" alt="Handwritten guest list for Meenakshi & Arvind">

### 02 Tables

| Field | Type this |
|---|---|
| Tables | 5 |
| Seats per table | 8 |
| Warm tables | 2 |
| Draughty tables | 1 |
| Every nth table is accessible | 5 |

### 03 Rules: 5 that pass (paste all together)

```text
Shanti aunty should sit with Paati
Murthy Uncle aur Suresh Nair ko alag rakhna
Priyanka aur Salma saath baithengi
Keep Joseph away from Deepak
Divya wants to sit with Priyanka
```

Expected: 5 rule cards, then a plan with **18 guests seated**, **0 rules broken** and 2/2 elders at warm tables.

### 03 Rules: 5 that fail (paste one at a time)

**Fail 1:** 9 people at one table, but a table has 8 seats.

```text
Paati, Raghavan, Vasudha, Divya, Thatha, Suresh, Latha, Kiran aur Deepak sab ek hi table pe baithenge
```

> The rule 'together: Paati, Raghavan Iyengar, Vasudha, Divya Iyengar and 5 more' puts 9 people at one table, but the biggest table has 8 seats. Remove some names or make tables bigger.

**Fail 2:** 6 people at 6 different tables, but there are only 5 tables.

```text
Deepak, Priyanka, Joseph, Salma, Murthy Uncle and Shanti aunty must all be at different tables
```

> The rule 'apart: Deepak, Priyanka, Joseph, Salma and 2 more' needs 6 different tables, but there are only 5.

**Fail 3:** Latha is in both groups, so all 9 people need one table of 8.

```text
Raghavan, Vasudha, Divya, Suresh and Latha sit together. Latha, Priyanka, Joseph, Salma and Deepak sit together
```

> Your 'together' wishes link 9 people (Raghavan Iyengar, Vasudha, Divya Iyengar, Suresh Nair and 5 more) to one table, but the biggest table has 8 seats.

**Fail 4:** a chain: the first two wishes put Deepak and Murthy Uncle at one table.

```text
Deepak sits with Joseph. Joseph sits with Murthy Uncle. Keep Deepak away from Murthy Uncle
```

> Deepak and Murthy Uncle must be apart, but your 'together' wishes link them to the same table. Remove one of the two wishes.

**Fail 5:** both use wheelchairs, and only Table 1 is accessible.

```text
Paati aur Thatha ko alag table pe bithana
```

> The rule 'apart: Paati, Thatha Nair' cannot be met: Paati, Thatha Nair use wheelchairs, but there is only 1 accessible table.

---

<a id="test-4"></a>
## Test 4: Fatima & Imran (CSV)

### 01 Guests

Upload [`4-fatima-imran.csv`](4-fatima-imran.csv). Expected: **30 guests**.

### 02 Tables

| Field | Type this |
|---|---|
| Tables | 5 |
| Seats per table | 8 |
| Warm tables | 2 |
| Draughty tables | 1 |
| Every nth table is accessible | 5 |

### 03 Rules: 5 that pass (paste all together)

```text
Keep Javed Ansari away from Irfan Sheikh
Sneha Pillai aur Kavya Rao saath baithengi
Nadeem Akhtar aur Yusuf Baig ko alag rakhna
Ayesha Noor should sit with Sana Khan
David Thomas sits with Rahul Verma
```

Expected: 5 rule cards, then a plan with **30 guests seated**, **0 rules broken** and 4/4 elders at warm tables.

### 03 Rules: 5 that fail (paste one at a time)

**Fail 1:** 9 people at one table, but a table has 8 seats.

```text
Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor, Kavya Rao, Nadeem Akhtar, Yusuf Baig, Arif Khan and Rehan Khan must all sit at one table
```

> The rule 'together: Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor and 5 more' puts 9 people at one table, but the biggest table has 8 seats. Remove some names or make tables bigger.

**Fail 2:** 6 people at 6 different tables, but there are only 5 tables.

```text
Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor, Kavya Rao and Nadeem Akhtar must all be at different tables
```

> The rule 'apart: Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor and 2 more' needs 6 different tables, but there are only 5.

**Fail 3:** Kavya Rao is in both groups, so all 9 people need one table of 8.

```text
Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor and Kavya Rao sit together. Kavya Rao, Nadeem Akhtar, Yusuf Baig, Arif Khan and Rehan Khan sit together
```

> Your 'together' wishes link 9 people (Rahul Verma, Sneha Pillai, David Thomas, Ayesha Noor and 5 more) to one table, but the biggest table has 8 seats.

**Fail 4:** a chain: the first two wishes put Rahul and Yusuf at one table.

```text
Rahul Verma sits with David Thomas. David Thomas sits with Yusuf Baig. Keep Rahul Verma away from Yusuf Baig
```

> Rahul Verma and Yusuf Baig must be apart, but your 'together' wishes link them to the same table. Remove one of the two wishes.

**Fail 5:** both use wheelchairs, and only Table 1 is accessible.

```text
Nani Siddiqui aur Dada Qureshi ko alag table pe bithana
```

> The rule 'apart: Nani Siddiqui, Dada Qureshi' cannot be met: Nani Siddiqui, Dada Qureshi use wheelchairs, but there is only 1 accessible table.

---

<a id="test-5"></a>
## Test 5: Riya & Aditya (CSV)

### 01 Guests

Upload [`5-riya-aditya.csv`](5-riya-aditya.csv). Expected: **60 guests**.

### 02 Tables

| Field | Type this |
|---|---|
| Tables | 10 |
| Seats per table | 8 |
| Warm tables | 3 |
| Draughty tables | 2 |
| Every nth table is accessible | 10 |

### 03 Rules: 5 that pass (paste all together)

```text
Keep Nilesh Shah away from Mahesh Joshi
Aarti Singh aur Nisha Iyer saath baithengi
Ganesh Pawar aur Vijay Bhosale ko door rakhna
Dadi Joshi should sit with Nani Mehta
Varun Sethi, Gaurav Bansal and Karan Malhotra want one table
```

Expected: 5 rule cards, then a plan with **60 guests seated**, **0 rules broken** and 5/6 elders at warm tables.

### 03 Rules: 5 that fail (paste one at a time)

**Fail 1:** 9 people at one table, but a table has 8 seats.

```text
Aarti Singh, Manav Kapoor, Leena George, Farhan Ali, Nisha Iyer, Varun Sethi, Tina Dsouza, Gaurav Bansal and Mitesh Solanki must all sit at one table
```

> The rule 'together: Aarti Singh, Manav Kapoor, Leena George, Farhan Ali and 5 more' puts 9 people at one table, but the biggest table has 8 seats. Remove some names or make tables bigger.

**Fail 2:** 11 people at 11 different tables, but there are only 10 tables.

```text
Aarti Singh, Manav Kapoor, Leena George, Farhan Ali, Nisha Iyer, Varun Sethi, Tina Dsouza, Gaurav Bansal, Mitesh Solanki, Shreya Ghosh and Karan Malhotra must all be at different tables
```

> The rule 'apart: Aarti Singh, Manav Kapoor, Leena George, Farhan Ali and 7 more' needs 11 different tables, but there are only 10.

**Fail 3:** Nisha Iyer is in both groups, so all 9 people need one table of 8.

```text
Aarti Singh, Manav Kapoor, Leena George, Farhan Ali and Nisha Iyer sit together. Nisha Iyer, Varun Sethi, Tina Dsouza, Gaurav Bansal and Mitesh Solanki sit together
```

> Your 'together' wishes link 9 people (Aarti Singh, Manav Kapoor, Leena George, Farhan Ali and 5 more) to one table, but the biggest table has 8 seats.

**Fail 4:** a chain: the first two wishes put Farhan and Shreya at one table.

```text
Farhan Ali sits with Manav Kapoor. Manav Kapoor sits with Shreya Ghosh. Keep Farhan Ali away from Shreya Ghosh
```

> Farhan Ali and Shreya Ghosh must be apart, but your 'together' wishes link them to the same table. Remove one of the two wishes.

**Fail 5:** both use wheelchairs, and only Table 1 is accessible.

```text
Aai Patil aur Ba Desai ko alag table pe bithana
```

> The rule 'apart: Aai Patil, Ba Desai' cannot be met: Aai Patil, Ba Desai use wheelchairs, but there is only 1 accessible table.

---

## Run the same checks automatically

[`cases.json`](cases.json) holds these same settings and rules, and [`backend/tests/test_try_it.py`](../backend/tests/test_try_it.py) runs them:

```bash
cd backend
pip install -r src/requirements.txt pytest
pytest tests/test_try_it.py        # offline: replays recorded AI answers through the solver
SHAADI_LIVE_API=https://sgajrm0gf6.execute-api.ap-south-1.amazonaws.com pytest tests/test_try_it.py   # real files, real AI, real AWS
```
