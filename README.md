# Task 2: Correlation and Feature Importance

**Objective:** Identify the most important soil and climate measurements for crop recommendation, and test how correlated features affect the feature-importance ranking.

## Project Structure

| Path | Description |
|---|---|
| `task2_feature_importance.ipynb` | Full analysis, Steps 1–5 (code, outputs and findings) |
| `Task2_Writeup.docx` | Write-up: findings and interpretation |
| `Task2_Report.pdf` | Technical report: summary, methodology, model architecture, results, conclusions |
| `figures/` | Correlation matrix, feature-importance charts, stakeholder evidence chart |
| `data/Crop_recommendation.csv` | [Crop Recommendation dataset (Kaggle)](https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset), Apache-2.0 licence |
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
