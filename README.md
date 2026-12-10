# Task 2: Correlation and Feature Importance

**Objective:** Identify the most important soil and climate measurements for crop recommendation, and test how correlated features affect the feature-importance ranking.

**Dataset:** [Crop Recommendation (Kaggle)](https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset) · 2,200 samples · 7 features · 22 crops
**Model:** Random forest (300 trees) · 10 stratified train/test splits · **99.5% accuracy**

## Documents

| Document | Description |
|---|---|
| 📝 [WRITEUP.md](WRITEUP.md) | Write-up, readable directly on GitHub |
| 📄 [Task2_Writeup.docx](Task2_Writeup.docx) | Write-up, Word format (download) |
| 📊 [Task2_Report.pdf](Task2_Report.pdf) | Technical report: summary, methodology, model architecture, results, conclusions |
| 💻 [task2_feature_importance.ipynb](task2_feature_importance.ipynb) | Full analysis code with outputs (Steps 1–5) |

## Key Results

| Step | Result |
|---|---|
| 1. Most correlated pair | **Phosphorus (P) and potassium (K): Pearson r = 0.74**; driven by apple and grapes (r = 0.04 without them) |
| 2. Baseline importance | MDI: rainfall > humidity > K > P · Permutation: humidity > N > rainfall > K > P |
| 3. Remove one of the pair | Without P: K importance 0.16 → 0.33, rank 4th → 2nd · Without K: P rank 5th → 3rd · Accuracy −0.5 pp |
| 4. Feature treatment | P and K ranked as one group; no other features dropped or transformed (VIF < 3) |
| 5. Final top three | **1. Soil P+K · 2. Rainfall · 3. Humidity** |

### Correlation Matrix
![Correlation matrix](figures/correlation_matrix.png)

### Feature Importance Before and After Removing P or K
![Importance before and after](figures/importance_before_after.png)

### Final Feature Importance Ranking
![Final ranking](figures/importance_final.png)

### Key Evidence for Non-Technical Stakeholders
![Stakeholder evidence](figures/stakeholder_evidence.png)

> Rainfall, humidity and soil phosphorus/potassium alone give **97.7%** correct crop recommendations, against 99.5% with all seven measurements and 58.5% with nitrogen, temperature and pH alone.

## Project Structure

| Path | Description |
|---|---|
| `task2_feature_importance.ipynb` | Full analysis, Steps 1–5 (code, outputs and findings) |
| `WRITEUP.md`, `Task2_Writeup.docx` | Write-up of findings |
| `Task2_Report.pdf` | Technical report |
| `figures/` | Correlation matrix, P–K scatter, importance charts, stakeholder evidence chart |
| `data/Crop_recommendation.csv` | Source dataset (Apache-2.0 licence) |
| `requirements.txt` | Python dependencies |

## How to Run

```bash
pip install -r requirements.txt
jupyter notebook task2_feature_importance.ipynb   # Run All
```

- Python 3.10
- Runtime: about 3–4 minutes (importances averaged over 10 train/test splits)
- Fixed random seeds: results are fully reproducible

## Data Download (Kaggle API key required)

```bash
kaggle datasets download -d atharvaingle/crop-recommendation-dataset -p data --unzip
```
