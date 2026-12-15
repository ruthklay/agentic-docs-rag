# 🤖 Agentic Docs RAG

כלי Agentic Coding כמו Kiro, Claude Code ו-Cursor כותבים לעצמם תיעוד בקבצי md: הנחיות, מפרטים, תוכניות, יומני החלטות ותובנות.
כל כלי שומר את הקבצים בתיקייה משלו ובפורמט משלו, וכמעט אף אחד לא קורא אותם באמת.

**הפרויקט הזה הוא יישום RAG** שסורק את כל קבצי התיעוד של כל הכלים, מאחד אותם לשכבת ידע אחת, ומאפשר לשאול עליהם שאלות בצ'אט:

> 🙋 מה הצבע העיקרי שנבחר לדיזיין? · אילו שדות נוספו או הוסרו מטבלאות? · מה ההנחיה **העדכנית** לגבי RTL? · מה סומן כרגיש **בשבוע האחרון**?

המערכת משלבת שני סוגי חיפוש, ו-Router מחליט ביניהם לפי השאלה:

| סוג שאלה | דוגמה | המסלול |
|---|---|---|
| הסבר או פרט ספציפי | "איך מתקינים את המערכת?" | 🔎 **חיפוש סמנטי** (Pinecone + Cohere) |
| רשימה מלאה / העדכני ביותר / טווח זמן | "רשימת כל ההחלטות", "מה השתנה בשבוע האחרון" | 🗂️ **שליפה מנתונים מובנים** (`knowledge.json`) |

---

## 🛠️ סטאק

| רכיב | שימוש |
|---|---|
| **LlamaIndex** | Loading, Node Parsers, VectorStoreIndex, Retriever, Postprocessors, Response Synthesizer, Router (Selector), Structured Extraction |
| **LlamaIndex Workflows** | ארכיטקטורת Event-Driven (שלב ב') |
| **Cohere** | Embeddings (`embed-multilingual-v3.0`), Rerank (`rerank-v3.5`), LLM (`command-a-03-2025`) |
| **Pinecone** | מסד וקטורי (serverless). אם אין מפתח, יש גיבוי מקומי |
| **Gradio** | ממשק צ'אט |

---

## 📁 מבנה הפרויקט

```
agentic-docs-rag/
├── app.py                      # ממשק Gradio
├── scripts/
│   ├── prepare.py              # הכנת נתונים: אינדוקס ל-Pinecone + חילוץ מובנה
│   └── ask.py                  # שאלה מהטרמינל
├── docs_rag/
│   ├── config.py               # הגדרות, מודלים, משתני סביבה
│   ├── sources.py              # איתור קבצי ה-md של כל כלי
│   ├── loading.py              # Loading + Chunking (Markdown → Sentence)
│   ├── indexing.py             # Embedding + Pinecone + סנכרון חלקי
│   ├── mvp.py                  # שלב א': Retriever → Postprocessors → Synthesizer
│   ├── prompts.py
│   ├── extraction/             # שלב ג': סכמה + Structured Data Extraction
│   ├── structured/             # שפת שאילתות מובנית + יצירת שאילתה ע"י LLM
│   └── workflow/               # שלב ב'+ג': Workflow, Events, State, Validations
├── data/
│   ├── source_project/         # פרויקט לדוגמה עם תיעוד של Kiro, Claude Code, Cursor
│   └── knowledge.json          # נוצר ע"י prepare: הנתונים המובנים
├── docs/workflow.html          # תרשים זרימה של ה-Workflow
└── tests/                      # בדיקות (רצות בלי מפתחות API)
```

### הנתונים: פרויקט המקור
`data/source_project` מדמה פרויקט בשם **TaskNest** (מנהל משימות, React + FastAPI + PostgreSQL) שעבדו עליו עם שלושה כלים:

| כלי | איפה הוא שומר תיעוד | קבצים |
|---|---|---|
| Kiro | `.kiro/steering/*.md`, `.kiro/specs/**` | product, tech, structure, design, spec של תגובות |
| Claude Code | `CLAUDE.md`, `.claude/**/*.md` | הנחיות, יומן החלטות, changelog של ה-DB, תוכנית billing |
| Cursor | `.cursor/rules/*.mdc`, `.cursor/notes/*.md` | חוקי frontend/backend/testing, סיכום סשן |

בתיעוד יש בכוונה החלטות שהתעדכנו לאורך זמן (צבע ראשי Indigo ואחר כך Teal, הנחיית RTL ישנה וחדשה, Celery ואחר כך RQ), שינויי DB מתוארכים ומגבלה טכנית שחוזרת בכמה קבצים (512MB RAM).
כדי להריץ על פרויקט אחר, מגדירים `SOURCE_PROJECT_DIR` ב-`.env`. הכלים והתבניות מוגדרים ב-`TOOL_PATTERNS` שבקובץ [docs_rag/sources.py](docs_rag/sources.py).

---

## 🚀 התקנה והרצה

### 1. מפתחות API (שניהם חינמיים)

**Cohere**
1. נרשמים ב-https://dashboard.cohere.com
2. בתפריט **API Keys** כבר קיים מפתח **Trial**. מעתיקים אותו.
   (מפתח Trial הוא חינמי ומוגבל בקצב ובכמות חודשית. זה מספיק לפרויקט.)

**Pinecone**
1. נרשמים ב-https://app.pinecone.io (תוכנית Starter חינמית).
2. בתפריט **API Keys** יוצרים מפתח ומעתיקים אותו.
3. אין צורך ליצור index ידנית. הקוד יוצר index בשם `agentic-docs` (1024 ממדים, cosine) בהרצה הראשונה.

> 💡 **בלי Pinecone?** אם `PINECONE_API_KEY` ריק, המערכת עובדת ב**מצב מקומי**: הווקטורים נשמרים ב-`data/vector_store/`
> (ה-vector store המובנה של LlamaIndex). כל השאר זהה. ברגע שמוסיפים מפתח, ההרצה הבאה של `prepare` מאנדקסת ל-Pinecone.

### 2. סביבה

נדרש Python 3.11 עד 3.13.

```bash
git clone <repo-url>
cd agentic-docs-rag
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

יוצרים קובץ `.env` מתוך הדוגמה וממלאים את שני המפתחות:
```bash
copy .env.example .env      # Windows   (cp ב-macOS/Linux)
```

### 3. הכנת הנתונים
```bash
python -m scripts.prepare
```
הסקריפט עושה שני דברים:
1. **אינדוקס**: טוען את קבצי ה-md, חותך ל-chunks, מייצר embeddings ושומר ב-Pinecone עם metadata.
2. **חילוץ**: שולח כל קובץ ל-LLM, מחלץ החלטות, כללים, אזהרות ושינויי DB, ושומר ב-`data/knowledge.json`.

הרצה חוזרת מעבדת **רק קבצים שהשתנו** (לפי hash). כדי לבנות הכל מחדש: `--full`.

### 4. הרצה
```bash
python app.py                   # ממשק צ'אט: http://127.0.0.1:7860
python -m scripts.ask "What is the primary color?"   # או מהטרמינל
python -m docs_rag.mvp "How do I install?"           # גרסת ה-MVP של שלב א'
```

### 5. בדיקות
```bash
pytest
```
הבדיקות מריצות את ה-Workflow האמיתי עם רכיבים מזויפים (retriever, LLM, selector), ולכן לא צריך בשבילן מפתחות API.

> 💡 **שאלות "בשבוע האחרון"**: התאריכים בנתוני הדוגמה הם מדצמבר 2026. כשמריצים מאוחר יותר, אפשר להגדיר
> `RAG_TODAY=2026-12-15` ב-`.env`, ואז המערכת "חושבת" שהיום הוא התאריך הזה.

> ⚠️ **Windows עם Smart App Control**: חלק מהגרסאות החדשות של `sqlalchemy`, `regex` ו-`gradio` נחסמות.
> ב-`requirements.txt` נעולות גרסאות שעובדות.

---

## 💬 דוגמאות לשאלות

| שאלה | מסלול צפוי | מה מצופה בתשובה |
|---|---|---|
| How do I install the project locally? | סמנטי | docker compose, uv sync, alembic, pnpm (Kiro `tech.md`) |
| מה הצבע העיקרי שנבחר לדיזיין של המערכת? | סמנטי | Teal `#0F766E`, שהחליף את Indigo ב-28.11 |
| לאילו שפות הוחלט לתרגם את הכיתובים בממשק? | סמנטי | עברית ואנגלית, וערבית שנוספה ב-3.12 |
| איזה רכיב במערכת הוגדר כבעייתי או רגיש במיוחד? | סמנטי / מובנה | JWT refresh, Stripe webhook, worker ההתראות |
| האם קיימת מגבלה טכנית שחוזרת בכמה מסמכים? | סמנטי | 512MB RAM (Kiro, Claude Code, Cursor) |
| תן לי רשימה של כל ההחלטות הטכניות שהתקבלו | מובנה | כל ה-decisions מכל הקבצים |
| אילו שדות נוספו או הוסרו מטבלאות קיימות? | מובנה | `due_date`, `priority`, `locale`, הסרת `phone`, שינוי שם של `owner` |
| מה ההנחיה **העדכנית** לגבי RTL? | מובנה (`latest_per_topic`) | logical properties ו-`dir` דינמי (8.12) |
| מה סומן כרגיש בשבוע האחרון? | מובנה (`since`) | webhook של Stripe, worker ההתראות |
| האם נעשה שינוי במבנה ה-DB בחודש האחרון? | מובנה (`since`) | המיגרציות 0003 עד 0005 |

בממשק מוצגים מתחת לכל תשובה **המסלול שנבחר**, **השאילתה המובנית** (אם הייתה) ו**המקורות** (כלי, קובץ, שורות).

---

## 🏗️ ארכיטקטורה

### שלב א': MVP
`Loading → Chunking → Embedding → VectorStoreIndex/Pinecone` ובזמן שאלה `Retrieve → Postprocess → Synthesize`.

- **Loading**: `SimpleDirectoryReader` עם `exclude_hidden=False`, כי תיקיות הכלים (`.kiro`, `.cursor`) מוסתרות.
  לכל מסמך מוצמד metadata: `tool`, `file`, `file_hash`, `last_modified`.
- **Chunking** בשני מעברים: `MarkdownNodeParser` חותך לפי כותרות, כך ש-chunk לא מערבב שני נושאים ונשמר מסלול הכותרות.
  אחריו `SentenceSplitter` חותך סקשנים ארוכים. לכל node נשמרים גם `section` ו-`line_start`/`line_end`.
- **Embedding**: רק `tool`, `file` ו-`section` נכנסים לטקסט שעובר embedding. ה-hash ומספרי השורות לא, כדי לא "ללכלך" את הווקטור.
  `input_type` נשאר ריק כדי ש-LlamaIndex ישלח `search_document` באינדוקס ו-`search_query` בשאלה.
  ב-Starter הוגדר תמיד `search_document`, ובגלל זה גם השאלות קיבלו embedding כאילו הן מסמכים.
- **מודל רב-לשוני**: הקבצים באנגלית והשאלות לרוב בעברית. `embed-multilingual-v3.0` מאפשר חיפוש בין שפות.
- **Postprocessing**: `SimilarityPostprocessor` מסנן תוצאות חלשות, ו-`CohereRerank` מדרג מחדש ומשאיר את 4 הטובות.
- **Synthesizing**: `get_response_synthesizer(response_mode="compact")` עם prompt שמחייב ציון מקורות, העדפה של המידע העדכני ותשובה בשפת השאלה.

### שלב ב': Event-Driven Workflow
תרשים מלא: [docs/workflow.html](docs/workflow.html) (פותחים בדפדפן).

```mermaid
flowchart TD
    START([StartEvent]) --> V[validate_input]
    V -- invalid --> STOP1([StopEvent: הודעת שגיאה])
    V -- QuestionValidated --> R{{route - LLM Selector}}
    R -- SemanticSearchEvent --> RET[retrieve]
    R -- StructuredQueryEvent --> GQ[generate_structured_query]
    RET -- NodesRetrieved --> EV{evaluate_retrieval}
    EV -- ContextReady --> SYN[synthesize]
    EV -- LowConfidenceEvent --> RW[rewrite_query]
    RW -- SemanticSearchEvent --> RET
    EV -- "ריק אחרי כל הניסיונות" --> GQ
    GQ -- StructuredQueryReady --> RUN[run_structured_query]
    RUN -- StructuredResultsEvent --> ANS[answer_from_structured]
    RUN -- "0 תוצאות" --> RET
    SYN --> STOP([StopEvent: תשובה + מקורות])
    ANS --> STOP
```

#### בדיקות וולידציה
| בדיקה | איפה | מה קורה |
|---|---|---|
| קלט ריק, קצר מדי, ארוך מדי או בלי מילים | `validate_input` | עצירה מיידית עם הודעה, בלי קריאה ל-LLM |
| אין תוצאות או confidence נמוך | `evaluate_retrieval` | ניסוח מחדש של השאילתה (באנגלית ועם מילות מפתח) וחיפוש נוסף |
| confidence עדיין נמוך אחרי 2 ניסיונות | `evaluate_retrieval` | עונה, אבל עם אזהרת ⚠️ ביטחון נמוך |
| אין תוצאות בכלל בחיפוש הסמנטי | `evaluate_retrieval` | מעבר למסלול המובנה (כיוון אחר) |
| שאילתה מובנית לא תקינה (enum לא קיים, `since > until`) | Pydantic ב-`generate_structured_query` | מעבר לחיפוש סמנטי |
| 0 פריטים בשליפה המובנית | `run_structured_query` | מעבר לחיפוש סמנטי |
| ה-Router נכשל | `route` | ברירת מחדל: חיפוש סמנטי |
| `knowledge.json` לא קיים | `route` | חיפוש סמנטי בלבד |

#### 💡 דיון
**איך מחלקים ל-Steps?** כל Step עושה פעולה אחת עם החלטה אחת בסופה.
החיפוש (`retrieve`) וההערכה שלו (`evaluate_retrieval`) הם שני Steps נפרדים, כי ההערכה היא נקודת הסתעפות: ממנה אפשר לענות, לחפש שוב או לעבור מסלול.
החלוקה נקבעת לפי **נקודות ההחלטה** בזרימה, לא לפי "פונקציות". Step שהיה רק ממשיך תמיד ל-Step הבא היה מאוחד איתו.

**האם Step חייב לכלול קריאה ל-LLM?** לא. 4 מתוך 9 ה-Steps (`validate_input`, `retrieve`, `evaluate_retrieval`, `run_structured_query`) הם קוד דטרמיניסטי.
למעשה, כדאי להוציא מה-LLM כל החלטה שאפשר לקבל בקוד: היא זולה, מהירה, צפויה וניתנת לבדיקה.
גם בשליפה המובנית ה-LLM רק **ממלא** אובייקט שאילתה מוגדר מראש, והסינון עצמו הוא קוד Python.

**האם צריך State?** כן, בגלל הלולאות. ה-Workflow יכול לחזור מ-`rewrite_query` ל-`retrieve`, ולעבור בין המסלול הסמנטי למובנה בשני הכיוונים.
בלי מונה ניסיונות ובלי דגלים של "כבר ניסינו את המסלול הזה" הייתה נוצרת לולאה אינסופית.
ה-State מוגדר כמודל Pydantic מוקלד (`RAGState`) ומנוהל דרך `ctx.store`.

**מה ב-Event ומה ב-State?**
- **Event**: מה שה-Step **הבא** צריך כדי לעבוד, כלומר התוצר של ה-Step הנוכחי (ה-nodes שנמצאו, השאילתה שנוסחה מחדש, תוצאות השליפה). Event הוא חד-פעמי וזורם קדימה.
- **State**: מה ש**כל הריצה** צריכה לזכור, גם Steps רחוקים: השאלה המקורית, מספר הניסיונות, אילו מסלולים נוסו, המסלול שנבחר והסיבה, ו-trace.
  כלל אצבע: אם מידע צריך "לקפוץ" מעל כמה Steps, או לשרוד לולאה, מקומו ב-State.

### שלב ג': Data Extraction + Routing

#### הסכמה ([docs_rag/extraction/schema.py](docs_rag/extraction/schema.py))
ארבעה סוגי פריטים. לכולם יש שדות משותפים: `id`, `title`, `summary`, `topic`, `tags`, `status` (active / superseded / proposed), `observed_at` ו-`source` (tool, file, anchor, line_range).

| סוג | שדות נוספים |
|---|---|
| `decisions` | `rationale` |
| `rules` | `scope` |
| `warnings` | `area`, `severity` |
| `db_changes` | `table`, `change_type`, `fields` |

**`topic`** הוא מפתח נושא מנורמל (`rtl`, `primary-color`). כך אפשר לזהות שני פריטים על אותו נושא ולהחזיר רק את **העדכני** (`latest_per_topic`).

#### החילוץ ([docs_rag/extraction/extract.py](docs_rag/extraction/extract.py))
- כל קובץ נשלח ל-LLM **עם מספרי שורות**, וה-LLM ממלא את מודל ה-Pydantic `FileExtraction` דרך `llm.structured_predict`, שמשתמש ב-tool calling של Cohere.
- את מה שלא כדאי שה-LLM ינחש הקוד משלים בעצמו: מזהים, הכותרת של הסקשן (לפי מספר השורה) ו-fallback לתאריך.
  סדר העדיפויות לתאריך: תאריך מפורש בטקסט, אחריו תאריך בכותרת שמעל הפריט, ורק בסוף זמן השינוי של הקובץ.
- כל פריט עובר ולידציה מול הסכמה לפני שהוא נשמר.
- החילוץ חלקי: קובץ שה-hash שלו לא השתנה שומר את הפריטים שלו בלי קריאה חוזרת ל-LLM.

#### Router ושליפה
1. **Router**: `LLMSingleSelector`, אותו רכיב ש-`RouterQueryEngine` משתמש בו, בוחר בין `semantic_search` ל-`structured_query` לפי תיאור של כל מסלול.
2. **Text-to-Query**: ה-LLM ממלא `StructuredQuery`, שפת שאילתות קטנה מעל הסכמה (`item_types`, `keywords`, `since`/`until`, `latest_per_topic`, `severities`, `tables`...).
   ה-prompt מקבל את **התאריך של היום** ואת **רשימת הנושאים הקיימים**, כדי שיוכל לתרגם "בשבוע האחרון" ל-`since` ולבחור מילות מפתח שבאמת מופיעות בנתונים.
3. **הרצה**: `KnowledgeStore.run()` מסנן את ה-JSON בקוד. אין `eval` ואין SQL שה-LLM כתב.
4. **ניסוח**: התוצאות המלאות נשלחות ל-LLM, וה-prompt מדגיש שזו רשימה **מלאה** ושיש לכלול את כל הפריטים.

### 🔄 סנכרון
קבצי ה-md משתנים כל הזמן. `data/index_manifest.json` שומר hash לכל קובץ, ובכל סנכרון:
- קובץ חדש: מאונדקס.
- קובץ ששונה: כל הווקטורים שלו נמחקים לפי prefix של ה-id (`<sha1(path)>#`) ומאונדקסים מחדש.
- קובץ שנמחק: הווקטורים שלו נמחקים.

אפשר להריץ סנכרון מהממשק (כפתור 🔄) או מהטרמינל עם `python -m scripts.prepare`.

---

## 🔍 רפלקציה: מגבלות ידועות וכיווני שיפור

- **שאלות היברידיות**: שאלה כמו "למה הוחלט להחליף את Celery, ומה עוד השתנה באותו שבוע?" צריכה את שני המסלולים יחד, וה-Router בוחר רק אחד.
  שדרוג אפשרי: `LLMMultiSelector`, שמריץ את שני המסלולים במקביל ומאחד את התוצאות.
- **רגישות ה-Router לניסוח**: "מה הוחלט לגבי X" עשוי ללכת למסלול המובנה במקום לסמנטי, ולהפך.
  ה-fallbacks (0 תוצאות או חיפוש ריק גורמים למעבר מסלול) מפצים על חלק מהטעויות, אבל לא על תשובה חלקית מהמסלול הלא נכון.
- **מילות מפתח במסלול המובנה**: הסינון הוא התאמה של מחרוזת. אם ה-LLM בוחר מילה שלא מופיעה בפריט, הפריט לא יימצא.
  שדרוג אפשרי: חיפוש סמנטי גם על הפריטים המובנים (embedding לכל פריט).
- **תאריכים**: כשאין תאריך בטקסט, המערכת נופלת לזמן השינוי של הקובץ, ואחרי `git clone` הוא חסר משמעות.
  שדרוג אפשרי: לקחת את התאריך מ-`git log` או `git blame` של השורה.
- **שאלות על ה"מטא"** ("איזה כלי כתב הכי הרבה כללים?") לא נתמכות. זה דורש aggregation בשפת השאילתות.
- **ספי confidence** (`MIN_RERANK_SCORE`, `MIN_VECTOR_SCORE`) נקבעו לפי הערכה, וכדאי לכייל אותם מול סט שאלות אמיתי.
