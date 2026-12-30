# Fine-tuned Llama 3.2 3B: financial news sentiment

`finsight_llama_finetune.ipynb` teaches Llama 3.2 3B Instruct to label short financial news posts Bearish, Bullish or Neutral with QLoRA: the model is loaded in 4-bit form and frozen, and only small added matrices (LoRA adapters) are trained. Training used 8,913 posts for 2 epochs (LoRA rank 16, learning rate 2e-4) and took 38.8 minutes on one free Kaggle T4 GPU.

**Model:** [DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment](https://huggingface.co/DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment). Built with Llama.

## Results

Measured on 2,333 posts the model never saw. Posts that also appear in the training data were removed from the test set, and no settings were changed after seeing the test scores.

| Model | Accuracy | Macro-F1 |
|---|---|---|
| Always Neutral | 65.5% | 0.264 |
| Llama 3.2 3B, no examples | 52.0% | 0.544 |
| Llama 3.2 3B, 6 examples in the prompt | 66.9% | 0.657 |
| TF-IDF + logistic regression | 80.2% | 0.744 |
| **Llama 3.2 3B, fine-tuned** | **91.6%** | **0.894** |

Macro-F1 is the main score because about two thirds of the posts are Neutral, so accuracy alone can mislead. The gain over the best baseline has a 95% range of +0.131 to +0.171 (1,000 bootstrap samples).

| Label | Precision | Recall | Posts |
|---|---|---|---|
| Bearish | 0.853 | 0.869 | 335 |
| Bullish | 0.890 | 0.874 | 470 |
| Neutral | 0.938 | 0.939 | 1,528 |

Of the 196 mistakes, 188 mix up Neutral with a direction. Only 8 call bad news good or good news bad.

## Limits

- The data is short English posts from Twitter, mostly 2019 and 2020. It hasn't been tested on long filings.
- The dataset card doesn't say who assigned the labels or how.
- FinSight doesn't use this model yet: the running app answers questions with Gemini, Claude or Azure OpenAI.

## Run it again

Import the notebook into Kaggle with a GPU T4, internet access and a Kaggle secret named `HF_TOKEN`. `QUICK_TEST = True` checks that everything works in a few minutes; the results above are from `QUICK_TEST = False`. Access to [Llama 3.2](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) has to be requested from Meta.

Data: [zeroshot/twitter-financial-news-sentiment](https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment), MIT licence.

`sample_data.jsonl` and `app/dataset_builder.py` are an earlier question-and-answer format. They weren't used to train this model.
