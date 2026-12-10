# Correlation and Feature Importance

*Task 2 write-up | Crop Recommendation dataset*

---

The aim of this task was to find out which of seven soil and weather measurements matter most when recommending a crop, and whether that answer holds up when some of the measurements are related to each other. On the Crop Recommendation dataset (2,200 fields, 22 crops), a random forest reached 99.5% accuracy, so the real question was never how accurate the model could be, but what it was actually relying on.

### The correlated pair and what changed

The most correlated pair was phosphorus (P) and potassium (K), with a Pearson correlation of 0.74. The scatter plot showed that this comes almost entirely from apple and grapes, two crops that need very high levels of both; without them, the correlation falls to 0.04. When I removed P and retrained, K's permutation importance roughly doubled and it climbed from fourth to second place, while accuracy dropped by only half a point. Removing K instead lifted P from fifth to third. Either feature on its own is enough to pick out apple and grapes, so with both in the model the forest shared the credit between them, and each one covered for the other when shuffled.

### What I dropped, combined or transformed

I kept both P and K in the model, since each still adds a little accuracy, but ranked them as one group so the credit could not be split between them. Nothing else needed that treatment: no other pair was strongly correlated, and every VIF stayed below 3. I left the skewed features as they were, because tree splits are not affected by monotonic transforms. Nitrogen was the surprise. The model leaned on it heavily, yet retraining without it cost nothing, which means the same information is available through the other measurements. That is why my final ranking combines three importance methods instead of trusting any single one.

### Final top three and how I would explain it

The final top three are soil phosphorus and potassium (taken as one factor), rainfall and humidity, with the last two close enough to swap places depending on the method. For a non-technical audience I would skip the importance charts and show one comparison: using only these measurements, the model recommends the right crop 97.7% of the time, against 99.5% with all seven, while nitrogen, temperature and pH on their own manage just 58.5%. That single result makes the case without anyone needing to know how the model works.

---

*Formatted version: [Task2_Writeup.docx](Task2_Writeup.docx) · Full technical report: [Task2_Report.pdf](Task2_Report.pdf)*
