# Rummage

A shop search over 20,167 real products. It fixes typos, understands what you mean, and also takes a photo or a drawing. The shop is a heap of X-rayed things, like bags in an airport scanner. Search, and the scanner line picks out what you asked for.

![Typing a search with a typo: the scan line crosses the heap and the matches turn from X-rays into real objects](docs/rummage.webp)

## Is it any good?

I rebuilt this from a search I'd worked on before. That one mixed 40% meaning, 30% spelling and 30% keywords, and nobody had ever checked whether the mix was right. So this time the exam came first.

Amazon has published a dataset of real shoppers' searches where people judged which products were exactly right. 634 of its test searches have a right answer in this shop. This is how often it's in the first ten:

| | Old recipe | Keywords only | Meaning only | Rummage |
|---|---|---|---|---|
| As people typed them | 55% | 58% | 56% | **64%** |
| With one typo added | 37% | 32% | 33% | **62%** |

For photos, there's no published exam, so I made one from the products' own pictures:

| | First | In the first ten |
|---|---|---|
| The shop's photo, tilted, dimmed and blurred like a phone picture | 64% | 93% |
| A completely different photo of the same product | 24% | 46% |

Some honest notes:

- Read the scores as minimums. People only judged a few products per search, so a good answer nobody judged counts as a miss.
- The settings were tuned on the dataset's practice searches. The test searches were only used to report.
- The page folds other sizes and colours of the same thing into one. The scores count them separately.
- Drawing is the weakest part. On 24 rough doodles I made, it names the thing first time in about 6 out of 10, and within its five guesses in about 9 out of 10. They were also used to pick the settings, so expect a bit less from yours.

## How it works

Three judges mark every product, and the marks are added up.

1. **Words.** Keyword search (BM25) over names, kinds, colours and descriptions. Names count most.
2. **Meaning.** A small language model turns the search and every product into points, so "couch" lands near "sofa".
3. **Look.** A second model puts words and photos in the same space, so it can check whether a product's photo looks like what you typed. This is also what makes photo search work.

**Typos** are fixed before any of that. The fixer weighs how likely each slip is (neighbouring keys, swapped letters) against how common each word is in searches and products, and which words usually go together. If it changes something, the page says so and lets you insist on your spelling.

**Photos on white look alike** to the model, because it mostly notices "product photo on white". Spreading the points out evenly makes the real differences count, and half the numbers are enough.

**"Like this, but red"** starts with what looks and reads like the first thing, then favours the ones that match the change.

Everything runs on an ordinary processor with no paid services. A search takes about 0.05 seconds and the whole server needs about 420 MB of memory, or 450 in a crowd. Photos you upload are looked at once and never saved.

## Run it

Python 3.10 to 3.12.

```
pip install -r requirements.txt
python -m rummage.fetch
uvicorn rummage.server:app
```

The second line downloads the two models (177 MB) and checks they're the right files. Then open http://localhost:8000.

## Tests

```
pip install pytest httpx
pytest
```

`tests/live.py` uses a running copy the way a visitor would. On Linux it also fails if the server needs more than 470 MB, because the free host stops anything over 512.

## Files

- `rummage/shop.py`: the three judges, "like this, but" and drawings
- `rummage/words.py`: the typo fixer
- `rummage/keywords.py`: the keyword search
- `rummage/models.py`: the two models
- `rummage/old.py`: the old recipe, for comparison
- `rummage/server.py`: the website and its API
- `web/scene.js`: the X-rays and the heap
- `exam/`: how the exam was made, taken and reported
- `build/`: how the shop was made (both folders expect the datasets in `raw/`, or wherever `RUMMAGE_RAW` points)

## Credits

- Products and photos: [Amazon Berkeley Objects](https://amazon-berkeley-objects.s3.amazonaws.com/index.html) by Amazon.com, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit for the data goes to Matthieu Guillaumin, Thomas Dideriksen, Kenan Deng, Himanshu Arora, Jasmine Collins and Jitendra Malik. I picked 20,167 of the products, removed the backgrounds and shrank the pictures.
- Searches: Amazon's [Shopping Queries Dataset](https://github.com/amazon-science/esci-data), Apache 2.0.
- Models: [CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) (MIT) and [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2) (Apache 2.0).

Nothing here is for sale, and Amazon has no part in this project.
