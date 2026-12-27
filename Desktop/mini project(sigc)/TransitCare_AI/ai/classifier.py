"""TF-IDF + Naive Bayes, trained on a small DEMO dataset. Replace DATA with real complaints."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
DATA={"Driver behaviour":"driver rude shouted|driver used phone|driver was angry",
"Conductor behaviour":"conductor rude|conductor did not give ticket|conductor kept my change",
"Maintenance":"seat broken|window damaged door broken|brake noise engine fault",
"Delay":"bus came late|long delay waiting|bus left early",
"Overcrowding":"too crowded|no space overloaded|people hanging footboard",
"Unsafe driving":"rash driving overspeed|sudden braking dangerous|jumped signal",
"Cleanliness":"bus dirty|garbage smell|floor unclean",
"Missed stop":"bus did not stop|skipped my stop|driver ignored bus stop"}
X=[t for v in DATA.values() for t in v.split("|")]
y=[k for k,v in DATA.items() for _ in v.split("|")]
model=make_pipeline(TfidfVectorizer(),MultinomialNB(alpha=.3)).fit(X,y)
def classify(t):
    if not model[0].transform([t]).nnz: return "Other"
    return str(model.predict([t])[0])
