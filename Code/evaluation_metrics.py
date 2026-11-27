"""Evaluation metrics used in the validation of the revised manuscript (Sections 4-5):
opinion-unit matching (token Jaccard >= 0.5, greedy one-to-one; identical to bipartite matching on our data),
segmentation P/R/F1, aspect/polarity agreement, Krippendorff's alpha, ICC(2,1), course-level detection,
and the sentence-level supervised and clustering baselines. Functions are reproduced as executed.
Dependencies: numpy, pandas, scipy, scikit-learn."""
import re, numpy as np, pandas as pd
from scipy.stats import spearmanr, kendalltau
from sklearn.metrics import cohen_kappa_score, f1_score, accuracy_score
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

def toks(s): return re.findall(r"\w+", str(s).lower())


def jac(a,b):
    A,B=set(toks(a)),set(toks(b)); return len(A&B)/len(A|B) if A|B else 0


def kalpha(a,b):
    a=list(map(str,a)); b=list(map(str,b)); vals=a+b; cats=sorted(set(vals))
    idx={c:i for i,c in enumerate(cats)}; o=np.zeros((len(cats),)*2)
    for x,y in zip(a,b): o[idx[x],idx[y]]+=1; o[idx[y],idx[x]]+=1
    n=o.sum(); nc=o.sum(1); Do=n-np.trace(o); De=(n*n-(nc**2).sum())/(n-1)
    return 1-Do/De


def slug(s):
    s=str(s).replace('–','_').replace('—','_')
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+','_',s).strip('_')


def topov(var,ref,k=10):
    tr=np.sort(ref.values)[::-1][k-1]-1e-9; tv=np.sort(var.values)[::-1][k-1]-1e-9
    A=set(ref.index[ref>=tr]); B=set(var.index[var>=tv]); return f"{len(A&B)}/{len(A)}"


def course_sets(df,pol):
    d=df if pol is None else df[df.polarity==pol]
    return {a:set(d[d.aspect==a].text_id.map(t2c)) for a in VALID}


def course_macro(Lu,pol="negative"):
    Rs=course_sets(refU,pol); Ls=course_sets(Lu,pol)
    P=[len(Rs[a]&Ls[a])/len(Ls[a]) for a in VALID if Ls[a]]; Rr=[len(Rs[a]&Ls[a])/len(Rs[a]) for a in VALID if Rs[a]]
    return np.mean(P),np.mean(Rr)


def match(L,Rf,lspan,rspan):
    pairs=[]
    for tid,h in Rf.groupby("text_id"):
        l=L[L.text_id==tid]
        cand=sorted(((jac(a[lspan],b[rspan]),i,j) for i,a in l.iterrows() for j,b in h.iterrows()),key=lambda x:(-x[0],x[1],x[2]))
        ui,uj=set(),set()
        for s_,i,j in cand:
            if s_<0.5: break
            if i in ui or j in uj: continue
            ui.add(i); uj.add(j); pairs.append((i,j))
    return pd.DataFrame(pairs,columns=["li","ri"])


def load_run(name):
    d=json.load(open(f"exp/res_absa_{name}.json")); rows=[]
    for tid,r in d.items():
        for k,o in enumerate(r.get("opinions",[]) if r["ok"] else []):
            rows.append({"text_id":tid,"text_span":o["opinion_span"],"aspect":o["aspect"],"polarity":o["polarity"],"score":o["sentiment_score"]})
    us=[u for r in d.values() for u in r.get("usage",[])]
    meta={"fail":sum(not r["ok"] for r in d.values()),"attempts_gt1":sum(r.get("attempts",1)>1 for r in d.values()),
          "prompt_tok":sum(u.get("prompt_tokens",0) for u in us),"compl_tok":sum(u.get("completion_tokens",0) for u in us),
          "cost":sum(u.get("cost",0) or 0 for u in us),"latency":np.mean([r.get("latency",np.nan) for r in d.values() if r["ok"]])}
    return pd.DataFrame(rows),meta


def evaluate(L):
    m=match(L.reset_index(drop=True),ref,"text_span","adjudicated_opinion_span"); L=L.reset_index(drop=True)
    P=len(m)/len(L); Rr=len(m)/len(ref); a=L.loc[m.li].reset_index(drop=True); b=ref.loc[m.ri].reset_index(drop=True)
    cp,cr=course_macro(L)
    # comment-level aspect-polarity pairs
    def pairs(df,acol,pcol): return set(zip(df.text_id,df[acol],df[pcol]))
    Lp=pairs(L,"aspect","polarity"); Rp=pairs(ref,"adjudicated_aspect","adjudicated_polarity")
    pp=len(Lp&Rp)/len(Lp); pr=len(Lp&Rp)/len(Rp)
    return {"n_units":len(L),"seg_P":P,"seg_R":Rr,"seg_F1":2*P*Rr/(P+Rr),
            "asp_acc":accuracy_score(b.adjudicated_aspect,a.aspect),"asp_mF1":f1_score(b.adjudicated_aspect,a.aspect,average="macro"),"asp_k":cohen_kappa_score(b.adjudicated_aspect,a.aspect),
            "pol_acc":accuracy_score(b.adjudicated_polarity,a.polarity),"pol_k":cohen_kappa_score(b.adjudicated_polarity,a.polarity),
            "sent_rho":spearmanr(a.score.abs(),b.adjudicated_intensity_1_5).correlation,
            "pair_F1":2*pp*pr/(pp+pr),"course_P":cp,"course_R":cr}


def agree(L,B):
    L=L.reset_index(drop=True); B=B.reset_index(drop=True); m=match(L,B,"text_span","text_span")
    P=len(m)/len(L); Rr=len(m)/len(B); a=L.loc[m.li]; b=B.loc[m.ri]
    return {"unitF1_vs_prod":2*P*Rr/(P+Rr),"asp_k_vs_prod":cohen_kappa_score(b.aspect,a.aspect),"pol_k_vs_prod":cohen_kappa_score(b.polarity,a.polarity)}


def icc21(M):  # two-way random, absolute agreement, single rater
    M=np.asarray(M,float); n,k=M.shape; gm=M.mean()
    msr=k*((M.mean(1)-gm)**2).sum()/(n-1); msc=n*((M.mean(0)-gm)**2).sum()/(k-1)
    sse=((M-M.mean(1,keepdims=True)-M.mean(0,keepdims=True)+gm)**2).sum(); mse=sse/((n-1)*(k-1))
    return (msr-mse)/(msr+(k-1)*mse+k*(msc-mse)/n)


def sents(t):
    parts=re.split(r'(?<=[.!?…])\s+|\n+|;\s*', str(t))
    return [p.strip() for p in parts if len(re.findall(r'\w+',p))>=1]


def embed(lst):
    out=[]
    for i in range(0,len(lst),128):
        r=requests.post("https://ai-gateway.vercel.sh/v1/embeddings",headers={"Authorization":"Bearer "+os.environ["AI_GATEWAY_API_KEY"]},json={"model":"openai/text-embedding-3-large","input":lst[i:i+128]},timeout=120)
        out+= [d["embedding"] for d in r.json()["data"]]
    return np.array(out)


def supervised(feat):
    pa=np.empty(len(SEN),dtype=object); pp=np.empty(len(SEN),dtype=object)
    for k in range(5):
        tr=ref.text_id.map(fold_of).values!=k; te=SEN.text_id.map(fold_of).values==k
        if feat=="tfidf":
            vec=TfidfVectorizer(analyzer="char_wb",ngram_range=(2,5),min_df=2,sublinear_tf=True).fit(ref.adjudicated_opinion_span.astype(str)[tr])
            Xtr=vec.transform(ref.adjudicated_opinion_span.astype(str)[tr]); Xte=vec.transform(SEN.text_span[te])
        else: Xtr=Eref[tr]; Xte=Esen[te]
        for col,arr in [("adjudicated_aspect",pa),("adjudicated_polarity",pp)]:
            clf=LogisticRegression(max_iter=3000,C=4 if feat=="tfidf" else 2,class_weight="balanced").fit(Xtr,ref[col].values[tr]); arr[te]=clf.predict(Xte)
    L=SEN.copy(); L["aspect"]=pa; L["polarity"]=pp; L["score"]=np.where(pp=="negative",-0.5,np.where(pp=="positive",0.5,0)); return L


@validate_params(
    {
        "labels_true": ["array-like"],
        "labels_pred": ["array-like"],
    },
    prefer_skip_nested_validation=True,
)
def adjusted_rand_score(labels_true, labels_pred):
    """Rand index adjusted for chance.

    The Rand Index computes a similarity measure between two clusterings
    by considering all pairs of samples and counting pairs that are
    assigned in the same or different clusters in the predicted and
    true clusterings.

    The raw RI score is then "adjusted for chance" into the ARI score
    using the following scheme::

        ARI = (RI - Expected_RI) / (max(RI) - Expected_RI)

    The adjusted Rand index is thus ensured to have a value close to
    0.0 for random labeling independently of the number of clusters and
    samples and exactly 1.0 when the clusterings are identical (up to
    a permutation). The adjusted Rand index is bounded below by -0.5 for
    especially discordant clusterings.

    ARI is a symmetric measure::

        adjusted_rand_score(a, b) == adjusted_rand_score(b, a)

    Read more in the :ref:`User Guide <adjusted_rand_score>`.

    Parameters
    ----------
    labels_true : array-like of shape (n_samples,)
        Ground truth class labels to be used as a reference.

    labels_pred : array-like of shape (n_samples,)
        Cluster labels to evaluate.

    Returns
    -------
    ARI : float
       Similarity score between -0.5 and 1.0. Random labelings have an ARI
       close to 0.0. 1.0 stands for perfect match.

    See Also
    --------
    adjusted_mutual_info_score : Adjusted Mutual Information.

    References
    ----------
    .. [Hubert1985] L. Hubert and P. Arabie, Comparing Partitions,
      Journal of Classification 1985
      https://link.springer.com/article/10.1007%2FBF01908075

    .. [Steinley2004] D. Steinley, Properties of the Hubert-Arabie
      adjusted Rand index, Psychological Methods 2004

    .. [wk] https://en.wikipedia.org/wiki/Rand_index#Adjusted_Rand_index

    .. [Chacon] :doi:`Minimum adjusted Rand index for two clusterings of a given size,
      2022, J. E. Chacón and A. I. Rastrojo <10.1007/s11634-022-00491-w>`

    Examples
    --------
    Perfectly matching labelings have a score of 1 even

      >>> from sklearn.metrics.cluster import adjusted_rand_score
      >>> adjusted_rand_score([0, 0, 1, 1], [0, 0, 1, 1])
      1.0
      >>> adjusted_rand_score([0, 0, 1, 1], [1, 1, 0, 0])
      1.0

    Labelings that assign all classes members to the same clusters
    are complete but may not always be pure, hence penalized::

      >>> adjusted_rand_score([0, 0, 1, 2], [0, 0, 1, 1])
      0.57

    ARI is symmetric, so labelings that have pure clusters with members
    coming from the same classes but unnecessary splits are penalized::

      >>> adjusted_rand_score([0, 0, 1, 1], [0, 0, 1, 2])
      0.57

    If classes members are completely split across different clusters, the
    assignment is totally incomplete, hence the ARI is very low::

      >>> adjusted_rand_score([0, 0, 0, 0], [0, 1, 2, 3])
      0.0

    ARI may take a negative value for especially discordant labelings that
    are a worse choice than the expected value of random labels::

      >>> adjusted_rand_score([0, 0, 1, 1], [0, 1, 0, 1])
      -0.5

    See :ref:`sphx_glr_auto_examples_cluster_plot_adjusted_for_chance_measures.py`
    for a more detailed example.
    """
    (tn, fp), (fn, tp) = pair_confusion_matrix(labels_true, labels_pred)
    # convert to Python integer types, to avoid overflow or underflow
    tn, fp, fn, tp = int(tn), int(fp), int(fn), int(tp)

    # Special cases: empty data or full agreement
    if fn == 0 and fp == 0:
        return 1.0

    return 2.0 * (tp * tn - fn * fp) / ((tp + fn) * (fn + tn) + (tp + fp) * (fp + tn))


@validate_params(
    {
        "labels_true": ["array-like"],
        "labels_pred": ["array-like"],
        "average_method": [StrOptions({"arithmetic", "max", "min", "geometric"})],
    },
    prefer_skip_nested_validation=True,
)
def normalized_mutual_info_score(
    labels_true, labels_pred, *, average_method="arithmetic"
):
    """Normalized Mutual Information between two clusterings.

    Normalized Mutual Information (NMI) is a normalization of the Mutual
    Information (MI) score to scale the results between 0 (no mutual
    information) and 1 (perfect correlation). In this function, mutual
    information is normalized by some generalized mean of ``H(labels_true)``
    and ``H(labels_pred))``, defined by the `average_method`.

    This measure is not adjusted for chance. Therefore
    :func:`adjusted_mutual_info_score` might be preferred.

    This metric is independent of the absolute values of the labels:
    a permutation of the class or cluster label values won't change the
    score value in any way.

    This metric is furthermore symmetric: switching ``label_true`` with
    ``label_pred`` will return the same score value. This can be useful to
    measure the agreement of two independent label assignments strategies
    on the same dataset when the real ground truth is not known.

    Read more in the :ref:`User Guide <mutual_info_score>`.

    Parameters
    ----------
    labels_true : array-like of shape (n_samples,)
        A clustering of the data into disjoint subsets.

    labels_pred : array-like of shape (n_samples,)
        A clustering of the data into disjoint subsets.

    average_method : {'min', 'geometric', 'arithmetic', 'max'}, default='arithmetic'
        How to compute the normalizer in the denominator.

        .. versionadded:: 0.20

        .. versionchanged:: 0.22
           The default value of ``average_method`` changed from 'geometric' to
           'arithmetic'.

    Returns
    -------
    nmi : float
       Score between 0.0 and 1.0 in normalized nats (based on the natural
       logarithm). 1.0 stands for perfectly complete labeling.

    See Also
    --------
    v_measure_score : V-Measure (NMI with arithmetic mean option).
    adjusted_rand_score : Adjusted Rand Index.
    adjusted_mutual_info_score : Adjusted Mutual Information (adjusted
        against chance).

    Examples
    --------

    Perfect labelings are both homogeneous and complete, hence have
    score 1.0::

      >>> from sklearn.metrics.cluster import normalized_mutual_info_score
      >>> normalized_mutual_info_score([0, 0, 1, 1], [0, 0, 1, 1])
      1.0
      >>> normalized_mutual_info_score([0, 0, 1, 1], [1, 1, 0, 0])
      1.0

    If classes members are completely split across different clusters,
    the assignment is totally in-complete, hence the NMI is null::

      >>> normalized_mutual_info_score([0, 0, 0, 0], [0, 1, 2, 3])
      0.0
    """
    labels_true, labels_pred = check_clusterings(labels_true, labels_pred)
    classes = np.unique(labels_true)
    clusters = np.unique(labels_pred)

    # Special limit cases: no clustering since the data is not split.
    # It corresponds to both labellings having zero entropy.
    # This is a perfect match hence return 1.0.
    if (
        classes.shape[0] == clusters.shape[0] == 1
        or classes.shape[0] == clusters.shape[0] == 0
    ):
        return 1.0

    contingency = contingency_matrix(labels_true, labels_pred, sparse=True)
    contingency = contingency.astype(np.float64, copy=False)
    # Calculate the MI for the two clusterings
    mi = mutual_info_score(labels_true, labels_pred, contingency=contingency)

    # At this point mi = 0 can't be a perfect match (the special case of a single
    # cluster has been dealt with before). Hence, if mi = 0, the nmi must be 0 whatever
    # the normalization.
    if mi == 0:
        return 0.0

    # Calculate entropy for each labeling
    h_true, h_pred = _entropy(labels_true), _entropy(labels_pred)

    normalizer = _generalized_average(h_true, h_pred, average_method)
    return float(mi / normalizer)


def pair_course(L):
    Lp=set(zip(L.text_id,L.aspect,L.polarity)); Rp=set(zip(ref.text_id,ref.adjudicated_aspect,ref.adjudicated_polarity))
    pp=len(Lp&Rp)/len(Lp); pr=len(Lp&Rp)/len(Rp); cp,cr=course_macro(L)
    return {"pair_P":pp,"pair_R":pr,"pair_F1":2*pp*pr/(pp+pr),"course_P":cp,"course_R":cr}
