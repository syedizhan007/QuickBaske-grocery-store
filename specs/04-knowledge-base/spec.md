# Spec: Help center knowledge base

- Feature: 04 Knowledge base
- Status: Checked

## 1. Goal
Find grounded help center passages for customer questions, preserving their sources and refusing unsupported answers.

## 2. User stories
- As a customer, I want accurate sourced help so that I can understand delivery and refund policies.
- As staff, I want a repeatable index rebuild so that help changes can be indexed safely.

## 3. Rules
- K1: Only supplied Markdown help pages supply help knowledge.
- K2: Split by section heading and limit chunks to 800 characters with overlap and source metadata.
- K3: Index and search use the same configured embedding model.
- K4: Store embeddings in the selected Qdrant collection; cloud and local client selection is configured.
- K5: Rebuilding replaces the collection and reports pages and chunks without duplicates.
- K6: Return up to three best chunks with text, source, file and score in descending order.
- K7: If the best score is below the configured threshold return not found and no results.
- K8: A search failure returns a clear error instead of crashing.

## 4. Acceptance criteria
- K1-a: Given 03-delivery-times-and-fees.md, when pages load, then its file and title Delivery times and fees are retained.
- K2-a: Given Delivery fee, when split, then its source is Delivery times and fees › Delivery fee and its text includes Rs 150.
- K2-b: Given a section of 799, 800 or 801 characters, when split, then every chunk is at most 800 characters and long sections overlap.
- K3-a: Given fake embeddings, when indexing and searching an exact chunk, then the same embedding implementation is used and it is found.
- K4-a: Given in-memory Qdrant and collection quickbasket_help, when indexed, then that collection contains the chunks.
- K5-a: Given the supplied pages, when rebuilding twice, then both counts match and the stored point count equals the chunk count.
- K6-a: Given the delivery fee section, when searched, then up to three results are ordered by score and each includes text, source, file and score.
- K7-a: Given a 0.6 cutoff, when the best score is below 0.6, exactly 0.6, or above 0.6, then only the below-cutoff result is not found.
- K8-a: Given Qdrant is unavailable, when searching, then found is false, results empty and error is clear.

## 5. Edge cases
- Empty folder returns zero pages and chunks without inventing content.
- Missing collection and embedding failure are reported as search errors.
- A section heading with empty content does not produce an empty chunk.

## 6. Not included
- Customer agent, web chat, ticketing or staff policy changes.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Which knowledge is authoritative? | Only supplied help pages for customer help answers. |

## 8. Change log
- v1: initial feature specification.
