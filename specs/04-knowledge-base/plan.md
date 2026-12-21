# Plan: Help center knowledge base

- Spec: specs/04-knowledge-base/spec.md

## 1. Approach
Load Markdown pages as Documents, split their sections with bounded overlap, and rebuild a named Qdrant collection with configured embeddings. Search with the same embeddings and handle connection errors. Use local Qdrant for live checks and in-memory Qdrant with deterministic fake embeddings in tests.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/knowledge.py | New | Page loading, splitting, indexing, search |
| copilot/cli.py | Changed | rebuild-index command |
| tests/test_knowledge.py | New | Offline acceptance checks |

## 3. Data
Documents contain text and metadata file, title, heading and source. Search result: {found, results: [{text, source, file, score}], error}.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| load_help_pages | folder | Documents | K1 |
| split_pages | pages, max_chars | Documents | K2 |
| build_index | client, embeddings, collection, folder | pages and chunks | K3–K5 |
| HelpSearch.search | query | found, results, error | K3, K6–K8 |

## 5. Screens
CLI rebuild prints page and chunk counts.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_K1_load_pages | K1-a | tests/test_knowledge.py |
| test_K2_sections_and_boundaries | K2-a, K2-b | tests/test_knowledge.py |
| test_K3_K4_K5_rebuild | K3-a, K4-a, K5-a | tests/test_knowledge.py |
| test_K6_results | K6-a | tests/test_knowledge.py |
| test_K7_cutoff | K7-a | tests/test_knowledge.py |
| test_K8_failure | K8-a | tests/test_knowledge.py |

## 7. Risks
- Semantic retrieval cutoff may discard relevant results; start with specified 0.6 and tune using E1/E2 after evaluating real embeddings.
- Local Qdrant allows one process at a time; close clients after commands.
