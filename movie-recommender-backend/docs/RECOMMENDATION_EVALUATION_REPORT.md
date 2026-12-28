# How good are the recommendations?

This report compares **content-based filtering** with **popularity** on real ratings from 591 MovieLens users. The short answer:

- **Popularity finds more hidden favourites.** Of 10 recommended titles, 0.43 are hits with popularity and 0.29 with content-based filtering. The difference is larger than chance.
- **Content-based filtering knows the taste of the person.** Between two equally popular titles it picks the one the user liked in 69% of the cases. Popularity manages 59% at best, and guessing 50%.
- **It shows 30 times more of the catalogue**: 17.1% instead of 0.6%.

Both are useful, and neither is enough alone. This is the reason for a hybrid.

- [Method](#method)
- [Measures](#measures)
- [Choosing the weights](#choosing-the-weights)
- [Results](#results)
- [New users](#new-users)
- [What the results mean](#what-the-results-mean)
- [Speed with the real data](#speed-with-the-real-data)
- [Limitations](#limitations)
- [Repeating it](#repeating-it)
- [Adding collaborative filtering](#adding-collaborative-filtering)
- [Questions to expect](#questions-to-expect)

## Method

The idea: **hide some ratings of every person, and let the algorithm guess what was hidden.**

1. Take the 100,759 MovieLens ratings of 610 people. [DATASET_TECHNICAL_REPORT.md](DATASET_TECHNICAL_REPORT.md) explains where they come from. Users of our own app are not included, because their ratings already count in the popularity score.
2. Sort the ratings of each person by time and hide the **newest 20%**. The algorithm sees the older 80%, as in real use, where only the past is known. People with fewer than 5 ratings would be left out; here everybody has at least 19.
3. Ask for 10 recommendations. Titles that the person rated in the visible part are never recommended.
4. A recommended title is a **hit** when it is hidden and the person gave it **4 stars or more** (8 of 10). A hidden title with 3 stars is not a hit: the person watched it, but did not really like it.
5. Calculate the measures for each person, then the average over people. Somebody with 2,695 ratings counts as much as somebody with 19.

| | |
|---|---:|
| People in the evaluation | 591 of 610. The other 19 have no hidden title with 4 stars, so recall is not defined |
| Visible ratings (training part) | 80,613 |
| Hidden ratings (test part) | 20,146, and 9,353 of them have 4 stars or more |
| Candidates | 9,701 titles that have at least one MovieLens rating |

These rules were written down before the first result was seen: 4 stars, 20%, at least 5 ratings, and popularity from the training part as the main opponent.

**Why only 9,701 candidates and not all 15,065 titles?** MovieLens users could not rate the other titles, for example *Oppenheimer*, because their ratings end in 2018. Each of them would count as a mistake, although nobody knows if it is one.

### The algorithms

| Name | What it recommends | What it knows |
|---|---|---|
| **Content-based** | Titles whose metadata resembles what the person liked | Metadata, and the visible ratings of this person |
| **Popularity (training)** | The same list for everybody: the formula of the app, average and number of ratings | Only visible ratings. **The main opponent** |
| **Most rated (training)** | The titles with the most ratings, no matter how good | Only visible ratings |
| **Popularity (IMDb)** | The list the app really shows | IMDb votes of December 2026 |

The last one is separate on purpose. Its votes come from millions of people, many of them later than the hidden ratings, so it knows a part of the future. The two training lists do not.

### No looking at the answers

If an algorithm already knows a part of the answers, the numbers are good and mean nothing. This is called **data leakage**.

| Possible leak | Protection |
|---|---|
| Hidden ratings in the profile of the user | The profile is made only from the visible part. Tested |
| Hidden ratings in the popularity list | The two training lists are calculated only from the visible part. Tested |
| Hidden ratings in the content model | It knows no ratings at all, only metadata |
| Weights that were chosen to fit the test | A third part, the **validation part**, was used for this, see [below](#choosing-the-weights). Tested |
| Titles of the visible part as easy hits | They are removed from every list, also when the algorithm was shown only a few of them |

Two small effects remain and are named here for honesty. The split follows the time of each person, so a training list can contain ratings that somebody else gave later. And the candidates include titles that occur only in the hidden part. Neither helps content-based filtering more than its opponents.

## Measures

For a list of K titles:

| Measure | Question | Formula |
|---|---|---|
| Precision@K | How many of the K places are hits? | `hits / K` |
| Recall@K | How many of the hidden favourites were found? | `hits / hidden favourites` |
| F1@K | Are both good? | `2 * P * R / (P + R)` |
| NDCG@K | Are the hits near the top? | `DCG / best possible DCG`, where a hit at place `i` gives `1 / log2(i + 1)` |
| Coverage@K | How much of the catalogue is ever shown? | `different titles in all lists / candidates` |
| Ratings of a shown title | Does it show only what everybody knows? | Median number of training ratings. High means **popularity bias** |
| Time | How long does one call take? | Median in milliseconds, without database and network |

Precision, recall, F1 and NDCG are compared with `sklearn.metrics` in the tests.

**Example.** A person has 4 hidden favourites. The list has 10 titles, with hits at places 1 and 4. Precision is 2/10 = 0.2, recall 2/4 = 0.5, F1 is 0.29. The DCG is 1/log2(2) + 1/log2(5) = 1.43. The best list would have hits at places 1 to 4, which gives 2.56, so NDCG is 0.56.

### Right at equal popularity

The measures above reward showing famous titles, because everybody has rated them. So there is one more question: **does the algorithm know this person, or only what is famous?**

Every hidden favourite is compared with 20 titles that the person has not rated and that have the **same number of training ratings**. How often does the favourite get the higher score? Guessing gives 50%. Knowing what is popular does not help much, because both titles are equally popular.

## Choosing the weights

The content-based algorithm has a weight for each kind of metadata. The first values were guessed before there was real data: genres 0.35, actors 0.15. Are they good?

**The test part must not answer this question.** Trying many values and keeping the best for the test would be learning its answers. So the visible 80% was split again in the same way, into 64,503 ratings to learn from and 16,110 to check. This is the validation part. The test part was not used until everything was decided.

![Quality without each feature, and with only one](images/feature_weights.png)

- **Genres alone are weak**, although they had the highest weight. 55% of all titles are dramas, so thousands of titles look equal.
- **People matter most.** Actors alone find more favourites than the whole first version.
- **But genres and years are needed** to know the taste. Without genres the number of hits goes up, but the right side falls from 70% to 62%. The left side rewards famous films, the right side does not.

After that, 108 combinations were tried. Both measures agree on which are good (correlation 0.90):

| Genres | Actors | Directors | Writers | NDCG@10 | Right at equal popularity |
|---:|---:|---:|---:|---:|---:|
| 0.05 | 0.30 | 0.10 | 0.10 | 0.0399 | 70.0% (best NDCG) |
| **0.05** | **0.30** | **0.15** | **0.15** | **0.0385** | **70.1% (chosen)** |
| 0.05 | 0.20 | 0.10 | 0.15 | 0.0373 | 70.1% |
| 0.35 | 0.15 | 0.10 | 0.05 | 0.0220 | 65.5% (first guess) |
| 0.35 | 0.10 | 0.10 | 0.05 | 0.0197 | 65.5% (worst) |

The differences between the best ten are small. The chosen one is sixth in NDCG and second in the other measure. It has round values from the middle of this group, because the single best of many tries is partly luck. Two chosen values, 0.05 for genres and 0.30 for actors, are at the edge of what was tried, so better ones could exist outside.

The weight of the description stayed at 0.20 and could not be checked, because the dataset has no descriptions. That is fair: a missing part counts 0 for every title, so only the proportions of the others matter.

The validation part also decided what **new users** see, see [below](#new-users).

## Results

![Comparison of the four algorithms](images/evaluation_results.png)

| First 10 | Precision | Recall | F1 | NDCG | Coverage | Ratings of a shown title | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Content-based** | 0.0291 | 0.0279 | 0.0243 | 0.0371 | **17.1%** | **16** | 1.5 ms |
| Popularity (training) | 0.0428 | 0.0317 | 0.0291 | 0.0555 | 0.6% | 128 | < 0.1 ms |
| Most rated (training) | **0.0558** | **0.0475** | **0.0414** | **0.0734** | 1.0% | 201 | < 0.1 ms |
| Popularity (IMDb) | 0.0379 | 0.0355 | 0.0282 | 0.0498 | 0.5% | 128 | < 0.1 ms |
| *Random titles* | *0.0017* | | | | | | |

| First 5 | Precision | Recall | F1 | NDCG | Coverage |
|---|---:|---:|---:|---:|---:|
| **Content-based** | 0.0338 | 0.0149 | 0.0182 | 0.0376 | **10.2%** |
| Popularity (training) | 0.0494 | 0.0199 | 0.0233 | 0.0573 | 0.4% |
| Most rated (training) | **0.0680** | **0.0294** | **0.0343** | **0.0774** | 0.6% |
| Popularity (IMDb) | 0.0426 | 0.0212 | 0.0222 | 0.0487 | 0.2% |

| Right at equal popularity | |
|---|---:|
| **Content-based** | **69.1% ± 1.4%** |
| Popularity (IMDb) | 58.6% ± 1.7% |
| Popularity (training) | 57.6% ± 1.6% |
| Most rated (training) | 53.3% ± 1.1% |

### Is the difference real or chance?

All algorithms had the same people, so the difference can be calculated for each person. The table shows its average and the 95% interval. If the interval contains 0, the difference can be chance.

| Content-based minus | Precision@10 | Recall@10 | F1@10 | NDCG@10 |
|---|---:|---:|---:|---:|
| Popularity (training) | **-0.0137** ± 0.0083 | -0.0038 ± 0.0086 | -0.0048 ± 0.0064 | **-0.0184** ± 0.0112 |
| Most rated (training) | **-0.0267** ± 0.0098 | **-0.0195** ± 0.0103 | **-0.0171** ± 0.0077 | **-0.0363** ± 0.0132 |
| Popularity (IMDb) | **-0.0088** ± 0.0077 | -0.0075 ± 0.0088 | -0.0039 ± 0.0061 | **-0.0127** ± 0.0107 |

**Bold** is more than chance. Content-based filtering is clearly behind in precision and NDCG. In recall and F1 it is behind only the most rated titles.

## New users

What does the app show when it knows little? The same people were used again, but the app was told only their **first** ratings. Short lists are filled with popular titles, as the app does.

![Quality after the first ratings](images/evaluation_new_users.png)

| The app knows | NDCG@10 | Precision@10 | Coverage |
|---|---:|---:|---:|
| Nothing: popular titles | 0.0498 | 0.0379 | 0.5% |
| 3 genres: popular titles in these genres | 0.0518 | 0.0428 | 0.6% |
| 1 rating | 0.0275 | 0.0212 | 16.7% |
| 5 ratings | 0.0200 | 0.0144 | 19.9% |
| 20 ratings | 0.0266 | 0.0200 | 17.8% |
| All visible ratings (median 56) | 0.0371 | 0.0291 | 17.2% |

- **With only genres, popular titles in these genres are best.** Before, the app compared genres with TF-IDF, and thousands of titles had the same score. On the validation part this had an NDCG of only 0.008, against 0.043 for popular titles in the chosen genres. The app was changed for this reason.
- **The first ratings cost accuracy.** With one to twenty ratings, the lists become personal and leave the famous titles at once. With more ratings the quality grows again.
- **An improvement for later:** start with popular titles and give the personal part more weight with every rating. It was not built after seeing this, because then the test part would have been used for a decision.

The genres are **simulated**. MovieLens has no chosen genres, so the three most frequent ones of the titles that a person liked in the visible part were taken. Real people may choose differently.

## What the results mean

**Accuracy.** All numbers look low, and that is normal: 10 titles out of 9,701, and only about 8 hidden favourites for a typical person. Content-based filtering has 17 times the precision of random titles. Popularity has 25 times.

**Why does popularity win?** Mainly because of how the ratings were made. A title can be a hit only if the person *rated* it, and people rate what they know. A hidden favourite has 27 training ratings in the median, a candidate only 2. In MovieLens this is stronger than in real life: 59% of the people gave all their ratings within one day, going through lists of titles that the website showed them. A little-known film that they would love counts as a mistake.

**Personalisation.** This is what content-based filtering is good at. With popularity out of the way, it is right in 69% of the cases, against 59% for the better popularity list. Popularity is above 50% because its list also contains the average rating, and good films are liked more often.

**Coverage and popularity bias.** Over all people together, popularity shows 54 of the 9,701 titles and content-based filtering 1,662. Its titles have 16 ratings in the median and not 128. People discover something new, and small films get a chance.

**Real example.** With 10 points for *Parasite*, the app suggests *Okja*, *The Host*, *Snowpiercer*, *Mickey 17* and *Memories of Murder*, all by the same director. For *Spirited Away* the similar titles are five other films by Hayao Miyazaki. Popularity shows *Breaking Bad* to everybody.

**Cold start.** A new *title* is no problem, because metadata is enough. A new *user* is: popular titles are the better start.

**Which one is better?** Neither. Popularity is the safe choice for a stranger. Content-based filtering is the better choice for discovering titles that fit the person. The numbers do **not** show that content-based filtering beats popularity, and this report does not claim it.

### What could make it better

1. **Hybrid.** Combine the content score with popularity and collaborative filtering. The results show that each knows something the other does not.
2. **More weight for the person with every rating**, see [New users](#new-users).
3. **Descriptions**, from a source whose terms allow it. The algorithm already supports them.
4. **More people**, from `ml-32m`.
5. **Ask real users.** Only this shows if people like what they did not know.

## Speed with the real data

15,065 titles, 106,577 features, on 2 CPU cores with PostgreSQL 16, through the API:

| | |
|---|---:|
| Build the model, in the background | 1.9 s |
| Similar titles | 18 ms (p95 26) |
| Personal list, 10 ratings | 15 ms (p95 17) |
| Personal list, 500 ratings | 51 ms (p95 58) |
| New user with genres | 14 ms (p95 16) |
| Search | 11 ms (p95 13) |
| 30 clients at the same time | 80 requests per second, no errors |
| Memory of the server | 317 MB |

The time grows with the number of titles and not with its square. [CONTENT_BASED_TECHNICAL_REPORT.md](CONTENT_BASED_TECHNICAL_REPORT.md#speed-and-memory) has measurements up to 50,000 invented titles.

## Limitations

- **One small dataset.** `ml-latest-small` has 610 people, and its authors do not recommend it for research results that are shared. The conclusions are for this project and not for all recommender systems.
- **Movies only.** 87 of 2,933 series have MovieLens ratings. **How good the recommendations for series are was not measured.**
- **Old films only.** The ratings end in 2018.
- **Time means little here.** The order of the ratings is known, but 59% of the people gave all of them within one day. It is closer to a random split than to predicting next month.
- **Not rated is not disliked.** Offline tests cannot tell the difference. The numbers are good for comparing algorithms and not for saying how satisfied people are.
- **Today's IMDb votes.** Only *Popularity (IMDb)* is affected.
- **The algorithm alone was measured**, without the popular titles that the app adds to short lists. The part about new users includes them.
- **The weights fit films and MovieLens users.** They were chosen with other ratings than the test, but with the same people.

## Repeating it

After [importing the dataset](DATASET_TECHNICAL_REPORT.md#importing-it-safely):

```powershell
docker compose exec api python -m scripts.evaluate_recommenders                # the results of this report, 1 minute
docker compose exec api python -m scripts.evaluate_recommenders --validation   # while changing an algorithm
docker compose exec api python -m scripts.tune_content_weights --grid          # the weights, about 12 minutes
```

Everything is written to `data/evaluation/`: `report.md`, `results.csv`, `cold_start.csv`, the charts, `weights.md` and the split. The same data, options and seed give the same numbers, which was checked by running it twice. Only the times differ. In a database that also had the sample data, NDCG@10 is 0.0373 and not 0.0371, because 30 titles have a description there.

| Option | Default | |
|---|---|---|
| `--validation` | off | Hides ratings of the training part, and never looks at the test part |
| `--test-share` | 0.2 | Hidden part of each person |
| `--max-users` | 1000 | Random sample of people, 0 for all |
| `--seed` | 42 | |
| `--output` | `data/evaluation` | |

With less than 100 people or 500 titles, for example the sample data, the report and the charts warn that the numbers mean nothing.

## Adding collaborative filtering

Nothing in the content-based files has to change.

**1. Write the class.** The interface is in `app/recommenders/base.py`. Give it its ratings as an argument, so the evaluation can hand over only the training part:

```python
# app/recommenders/collaborative.py
class CollaborativeModel:
    def __init__(self, ratings: pd.DataFrame) -> None: ...  # user, imdb_id, score, rated_at

    def recommend_for_user(self, profile, limit) -> list[Recommendation]: ...

    def similar_titles(self, imdb_id, limit) -> list[Recommendation]: ...
```

**2. Compare it.** One line in `ALGORITHMS` in `scripts/evaluate_recommenders.py`:

```python
"Collaborative": lambda catalogue, train: CollaborativeModel(train),
```

It gets the same people, split, candidates, measures and charts, and the comparison with chance.

**3. Use it in the app.** A second class without arguments loads all ratings, and the registry creates it from the setting:

```python
class CollaborativeRecommender(CollaborativeModel):
    def __init__(self) -> None:
        with SessionLocal() as db:
            super().__init__(load_interactions(db))
```

```
RECOMMENDER=app.recommenders.collaborative:CollaborativeRecommender
```

Then `docker compose up -d` and check <http://localhost:8000/health>.

| Rule | Why |
|---|---|
| In the evaluation, learn **only** from `train` | `load_interactions()` and `load_training_ratings()` also return the hidden ratings. The results would be too good to be true |
| Use `profile.ratings` and not `profile.user_id` | In the evaluation the id is only a counter, and in the app the user is not in MovieLens |
| Tune with `--validation` | The test part is for the final result |
| `load_training_ratings()` includes ratings of the app | Good for the app and wrong for the evaluation |
| Return an empty list when nothing is known | The app then shows popular titles |

The next step, a hybrid, can hold both classes and combine their scores. Bring them to the same scale first, because a similarity and a predicted rating are different things.

## Questions to expect

**Your algorithm loses against a simple list. Is it bad?** It loses at guessing what somebody clicked on a website full of popular films. It wins at the thing it was made for, telling tastes apart. Published studies often find that popularity is hard to beat in offline tests.

**Why is 4 stars the limit?** The average rating is 3.5, so 4 stars mean *better than usual for me*. 48% of the ratings reach it.

**Why average over people and not over all recommendations?** Otherwise a few people with thousands of ratings would decide the result.

**Why not RMSE?** RMSE measures how exactly a rating is predicted. The app shows a list and no predicted ratings, so the quality of the list is what matters.

**Why is F1 not calculated from the average precision and recall?** It is calculated for each person and then averaged, like the other measures. So it can be lower than both averages.

**Did you try the test part again and again until it looked good?** No. The rules were fixed first, the weights were chosen with the validation part, and the result is worse than popularity in accuracy and is reported like that.

### Sources

- F. M. Harper, J. A. Konstan: *The MovieLens Datasets: History and Context*. ACM TiiS 5(4), article 19, 2015. <https://doi.org/10.1145/2827872>
- P. Cremonesi, Y. Koren, R. Turrin: *Performance of Recommender Algorithms on Top-N Recommendation Tasks*. RecSys 2010. Shows how strong popular titles are in tests of this kind.
- C. D. Manning, P. Raghavan, H. Schütze: *Introduction to Information Retrieval*, 2008. Chapter 8: precision, recall, F1 and NDCG.
- Information courtesy of IMDb (<https://www.imdb.com>). Used with permission.
