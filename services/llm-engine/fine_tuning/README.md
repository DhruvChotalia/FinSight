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

## Shrunk to run without a GPU

`finsight_llama_export.ipynb` merges the adapter into Llama 3.2 3B and stores the weights in about 4 bits each (`Q4_K_M`), so the model runs on an ordinary CPU with [llama.cpp](https://github.com/ggml-org/llama.cpp). The same 2,333 posts were tested again through the llama.cpp server:

| Version | Size | Accuracy | Macro-F1 |
|---|---|---|---|
| Fine-tuned adapter | | 91.6% | 0.894 |
| Shrunk model | 2.02 GB (16-bit: 6.43 GB) | 91.4% | 0.892 |

Median time per post was 1.7 seconds on Kaggle's 4-core CPU. **Model:** [DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment-GGUF](https://huggingface.co/DhruvChotalia/Llama-3.2-3B-FinSight-Sentiment-GGUF).

## How FinSight uses it

News headline → Kafka → NLP pipeline → `POST /sentiment` in the LLM engine → the llama.cpp server → the label is saved with the article in Neo4j → "Latest News" on the company page.

- The server can only answer with one of the three labels.
- If the model is off, the article is saved without a label. No other model fills in.

`.github/workflows/sentiment.yml` tests this path with the real model on a GitHub runner. To run it on your own computer, allow Docker about 6 GB of memory (4 GB wasn't enough next to the other services):

1. Download `llama-3.2-3b-finsight-sentiment-Q4_K_M.gguf` from the model page into `models/` in the project folder.
2. Run `docker compose --profile sentiment up -d`.

If the model runs somewhere else, set `SENTIMENT_MODEL_URL` in `services/llm-engine/.env` to its address.

## Limits

- The data is short English posts from Twitter, mostly 2019 and 2020. It hasn't been tested on long filings.
- The dataset card doesn't say who assigned the labels or how.
- FinSight uses it for one job, labelling news headlines. Questions are answered by Gemini, Claude or Azure OpenAI.

## Run it again

Import the notebook into Kaggle with a GPU T4, internet access and a Kaggle secret named `HF_TOKEN`. `QUICK_TEST = True` checks that everything works in a few minutes; the results above are from `QUICK_TEST = False`. Access to [Llama 3.2](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) has to be requested from Meta.

Data: [zeroshot/twitter-financial-news-sentiment](https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment), MIT licence.

`sample_data.jsonl` and `app/dataset_builder.py` are an earlier question-and-answer format. They weren't used to train this model.
