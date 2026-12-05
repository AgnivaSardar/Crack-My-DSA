import sys
from pathlib import Path
import json
from typing import List, Dict, Any, Optional

sys.path.append(str(Path(__file__).resolve().parent.parent))
from configs import config
from embeddings.embed_data import EmbeddingManager
from vectorstore.chroma_manager import ChromaManager
from rag.query_parser import QueryParameters, QueryParser

class LeetCodeRetriever:
    def __init__(self, embedding_manager: EmbeddingManager, chroma_manager: ChromaManager):
        self.embedder = embedding_manager
        self.db = chroma_manager
        self.query_parser = QueryParser()
        
        # Build a case-insensitive company name mapping from raw folders + cleaned JSON
        self.company_map = {}
        try:
            from configs import config
            data_dir = config.DATA_DIR
            if data_dir.exists():
                for item in data_dir.iterdir():
                    if item.is_dir() and not item.name.startswith("."):
                        self.company_map[item.name.lower()] = item.name
            cleaned_file = config.PROCESSED_DATA_DIR / "cleaned_problems.json"
            if cleaned_file.exists():
                with open(cleaned_file, "r", encoding="utf-8") as f:
                    for p in json.load(f):
                        comp = p.get("company")
                        if comp and comp.lower() not in self.company_map:
                            self.company_map[comp.lower()] = comp
        except Exception as e:
            print(f"[Retriever] Error building company map: {e}")

    def _extract_title_keywords(self, semantic_query: str) -> List[str]:
        """Extracts meaningful title search keywords, filtering out conversational filler words."""
        import re
        stop_words = {
            "how", "solve", "implement", "explain", "what", "does", "ask", "asked",
            "give", "show", "get", "top", "list", "questions", "question", "problems",
            "problem", "code", "with", "the", "for", "and", "about", "mostly", "from",
            "kind", "leetcode", "java", "python", "cpp", "c++", "next", "more", "all",
            "focusing", "strictly", "rated", "easy", "medium", "hard", "recently",
            "recent", "last", "days", "months", "time", "please", "can", "you", "find",
            "to", "in", "of", "on", "at", "by", "is", "it", "me", "my", "do", "we", "or", "an", "as"
        }
        words = re.findall(r'[a-z0-9]+', (semantic_query or "").lower())
        return [w for w in words if len(w) > 1 and w not in stop_words]

    def _compute_title_match_score(self, title: str, query_words: List[str]) -> float:
        """Scores how well a problem title matches extracted query keywords, favoring exact/tight matches."""
        if not query_words:
            return 0.0
        title_lower = (title or "").lower()
        title_tokens = title_lower.split()
        phrase = " ".join(query_words)
        matches = sum(1 for w in query_words if w in title_lower)
        if matches == 0:
            return 0.0
        coverage = matches / len(query_words)
        tightness = matches / max(1, len(title_tokens))
        exact_bonus = 2.0 if title_lower == phrase else (1.0 if (len(query_words) >= 2 and phrase in title_lower) else 0.0)
        return coverage + (0.4 * tightness) + exact_bonus

    def is_dsa_problem(self, title: str, slug: str, topics: List[str]) -> bool:
        """Helper to determine if a problem is a classic DSA question (excluding SQL, Pandas, JS syntax)."""
        title_lower = title.lower()
        slug_lower = slug.lower()
        topics_lower = [t.lower().strip() for t in topics]
        
        # 1. Non-DSA Topics
        non_dsa_topics = {"database", "shell", "concurrency"}
        if any(t in non_dsa_topics for t in topics_lower):
            return False
            
        # 2. Non-DSA Slug Keywords
        if "dataframe" in slug_lower or "pandas" in slug_lower:
            return False
        if "javascript" in slug_lower or "prototype" in slug_lower or "hello-world" in slug_lower:
            return False
            
        # 3. Check for SQL database questions that might not be tagged
        sql_keywords = {"salary", "department", "employee", "customer", "orders", "invoice", "product-table", "reformat-department"}
        if any(k in slug_lower for k in sql_keywords) and ("table" in slug_lower or "salary" in slug_lower or "employee" in slug_lower):
            return False
            
        return True

    def _count_listed_items(self, content_text: str) -> int:
        """Counts how many problems were listed in an assistant message."""
        import re
        if not content_text:
            return 0
        # Count markdown table data rows (exclude header and separator rows)
        table_rows = 0
        for line in content_text.splitlines():
            s = line.strip()
            if s.startswith("|") and s.count("|") >= 3:
                if re.match(r'^\|\s*[-:|\s]+$', s):
                    continue
                if re.search(r'\b(Problem Title|Difficulty|Frequency|LeetCode #)\b', s, re.IGNORECASE):
                    continue
                table_rows += 1
        if table_rows > 0:
            return table_rows

        # Fallback: count numbered list items or LC # references
        numbered = re.findall(r'^\s*\d+\.\s+.+', content_text, re.MULTILINE)
        if numbered:
            return len(numbered)
        lc_matches = re.findall(r'LC\s*#\d+', content_text)
        return len(lc_matches)

    def _infer_next_start_index(self, history: Optional[List[Dict[str, str]]]) -> int:
        """Infers the 1-based starting index for 'next N' / 'more' pagination queries from history."""
        import re
        if not history:
            return 1

        # 1. Check the most recent assistant message for an explicit range (e.g. "#11 to #20", "items 11 to 20")
        for m in reversed(history):
            if m.get("role") == "assistant":
                content_text = m.get("content", "")
                match_range = re.search(
                    r'(?:items?|problems?|questions?|results?|showing)\s*#?(\d+)\s*(?:to|–|-)\s*#?(\d+)',
                    content_text,
                    re.IGNORECASE
                )
                if match_range:
                    return max(1, int(match_range.group(2)) + 1)
                break

        # 2. Otherwise sum items shown across consecutive turns back to the original search query
        total_shown = 0
        for i in range(len(history) - 1, -1, -1):
            msg = history[i]
            role = msg.get("role")
            content = msg.get("content", "")
            if role == "assistant":
                total_shown += self._count_listed_items(content)
            elif role == "user":
                is_pag = bool(re.search(r'\b(next|more)\b', content.lower()))
                if not is_pag:
                    break
        return max(1, total_shown + 1)

    def retrieve_offline(self, parsed_params: QueryParameters, limit: int, wants_non_dsa: bool = False, start_index: int = 1) -> Dict[str, Any]:
        """Performs a direct keyword/metadata search on the cleaned JSON file without vector store or internet."""
        # Map company case-insensitively to database value
        if parsed_params.company:
            comp_lower = parsed_params.company.lower()
            if comp_lower in self.company_map:
                parsed_params.company = self.company_map[comp_lower]
                
        print("[Retriever] Performing offline JSON keyword search fallback...")
        cleaned_file = config.PROCESSED_DATA_DIR / "cleaned_problems.json"
        
        if not cleaned_file.exists():
            print(f"[Retriever] Offline Error: Cleaned problems file not found at {cleaned_file}")
            return {"results": [], "total_count": 0, "difficulty_breakdown": {}, "topic_breakdown": {}}
            
        try:
            with open(cleaned_file, "r", encoding="utf-8") as f:
                problems = json.load(f)
        except Exception as e:
            print(f"[Retriever] Error loading JSON file offline: {e}")
            return {"results": [], "total_count": 0, "difficulty_breakdown": {}, "topic_breakdown": {}}
            
        filtered_results = []
        
        # Extract filters
        target_company = parsed_params.company.lower() if parsed_params.company else None
        
        diff_list = []
        if parsed_params.difficulty:
            diff_list = [d.strip().lower() for d in parsed_params.difficulty.split(",") if d.strip()]
            if len(diff_list) >= 3:
                diff_list = []

        target_topic = parsed_params.topic.lower() if parsed_params.topic else None
        target_timeframe = parsed_params.timeframe
        
        valid_timeframes = [target_timeframe] if target_timeframe else []
        if target_timeframe == "3 months":
            valid_timeframes = ["30 days", "3 months"]
        elif target_timeframe == "6 months":
            valid_timeframes = ["30 days", "3 months", "6 months"]
        
        query_words = self._extract_title_keywords(parsed_params.semantic_query)
        norm_target_topic = target_topic.replace("-", " ") if target_topic else None
        
        for p in problems:
            # 1. Filter by Company
            if target_company and p.get("company", "").lower() != target_company:
                continue
                
            # 2. Filter by Difficulty
            if diff_list and p.get("difficulty", "").lower() not in diff_list:
                continue
                
            # 3. Filter by Topic
            topics_list = [t.lower().replace("-", " ") for t in p.get("topics", [])]
            topic_match = False
            if norm_target_topic:
                for t in topics_list:
                    if norm_target_topic in t or t in norm_target_topic:
                        topic_match = True
                        break
                if not topic_match:
                    continue
            
            # Exclude non-DSA if wants_non_dsa is False
            if not wants_non_dsa and not self.is_dsa_problem(p.get("title", ""), p.get("slug", ""), p.get("topics", [])):
                continue
                
            # Exclude by timeframe if specified
            if target_timeframe:
                p_timeframe = p.get("timeframe", "6+ months")
                if p_timeframe not in valid_timeframes:
                    continue
                    
            # 4. Rank by Keyword Similarity + Frequency
            title_val = p.get("title", "")
            keyword_score = self._compute_title_match_score(title_val, query_words)
            if (
                not target_company
                and not norm_target_topic
                and query_words
                and not parsed_params.wants_all
                and not parsed_params.is_count_query
                and parsed_params.sort_by is None
                and keyword_score == 0.0
            ):
                continue

            frequency = float(p.get("frequency", 0.0))
            freq_boost = (frequency / 100.0) * 0.5
            topic_boost = 0.2 if (norm_target_topic and topic_match) else 0.0
            
            total_score = keyword_score + freq_boost + topic_boost
            
            topics_str = ", ".join(p.get("topics", []))
            link = p.get("link", "")
            timeframe_val = p.get("timeframe", "6+ months")
            
            doc_text = (
                f"Company: {p.get('company')}\n"
                f"Question: {p.get('title')}\n"
                f"Difficulty: {p.get('difficulty')}\n"
                f"Timeframe: {timeframe_val}\n"
                f"Topics: {topics_str}\n"
                f"Link: {link}"
            )
            
            filtered_results.append({
                "id": f"{p.get('company').lower()}_{p.get('slug')}",
                "title": p.get("title"),
                "company": p.get("company"),
                "difficulty": p.get("difficulty"),
                "frequency": frequency,
                "acceptance_rate": p.get("acceptance_rate", 0.0),
                "timeframe": timeframe_val,
                "topics": topics_str,
                "link": link,
                "document": doc_text,
                "score": total_score
            })
            
        if not target_company:
            dedup = {}
            for r in filtered_results:
                t_key = (r.get("title") or "").strip().lower()
                existing = dedup.get(t_key)
                if not existing or (r["score"], r["frequency"]) > (existing["score"], existing["frequency"]):
                    dedup[t_key] = r
            filtered_results = list(dedup.values())

        # Compute total matching count and breakdown
        total_matching_count = len(filtered_results)
        diff_counts = {}
        topic_counts = {}
        for r in filtered_results:
            d = r.get("difficulty", "Medium")
            diff_counts[d] = diff_counts.get(d, 0) + 1
            t_list = [t.strip() for t in r.get("topics", "").split(",") if t.strip()]
            for t in t_list:
                topic_counts[t] = topic_counts.get(t, 0) + 1

        # Sort deterministically by requested metric or by score descending
        if parsed_params.sort_by == "frequency":
            filtered_results.sort(key=lambda x: (x["frequency"], x["acceptance_rate"], x["title"]), reverse=True)
        elif parsed_params.sort_by == "acceptance_rate":
            filtered_results.sort(key=lambda x: (x["acceptance_rate"], x["frequency"], x["title"]), reverse=True)
        else:
            filtered_results.sort(key=lambda x: (x["score"], x["frequency"], x["title"]), reverse=True)

        start_idx = max(1, start_index or 1)
        effective_limit = total_matching_count if (parsed_params.wants_all or limit >= 100) else min(limit, max(0, total_matching_count - (start_idx - 1)))
        paged_results = filtered_results[start_idx - 1 : start_idx - 1 + effective_limit]
        return {
            "results": paged_results,
            "total_count": total_matching_count,
            "difficulty_breakdown": diff_counts,
            "topic_breakdown": topic_counts,
            "batch_start": start_idx,
            "batch_end": start_idx - 1 + len(paged_results)
        }

    def extract_custom_list_from_history(self, chat_history: Optional[List[Dict[str, str]]]) -> List[Dict[str, Any]]:
        """Scans conversation history for user-provided custom problem lists or tier roadmaps."""
        if not chat_history:
            return []
            
        import re
        if not hasattr(self, "_title_map"):
            self._title_map = {}
            cleaned_file = config.PROCESSED_DATA_DIR / "cleaned_problems.json"
            if cleaned_file.exists():
                try:
                    with open(cleaned_file, "r", encoding="utf-8") as f:
                        for p in json.load(f):
                            t_clean = p.get('title', '').lower().replace(' ', '').replace('-', '')
                            if t_clean and t_clean not in self._title_map:
                                self._title_map[t_clean] = p
                except Exception as e:
                    print(f"[Retriever] Warning: Could not load title_map for custom lists: {e}")

        for msg in reversed(chat_history):
            content = msg.get('content', '')
            role = msg.get('role', '')
            if not content or role != 'user':
                continue
                
            current_tier = 'General'
            found_in_msg = []
            for line in content.splitlines():
                line_str = line.strip()
                if not line_str: continue
                tier_m = re.search(r'(Tier\s*\d+)', line_str, re.IGNORECASE)
                if tier_m:
                    current_tier = tier_m.group(1).title()
                    continue
                m = re.match(r'^(?:LC\s*#?|#)?(\d+)[\t\s\.\,\-]+(.+)$', line_str, re.IGNORECASE)
                if m and m.group(2).strip().lower() != 'problem':
                    raw_title = m.group(2).strip()
                    t_key = raw_title.lower().replace(' ', '').replace('-', '')
                    db_match = self._title_map.get(t_key)
                    slug = raw_title.lower().replace(' ', '-')
                    item = {
                        'lc_num': int(m.group(1)),
                        'title': db_match['title'] if db_match else raw_title,
                        'tier': current_tier,
                        'company': db_match.get('company', 'LeetCode') if db_match else 'LeetCode',
                        'difficulty': db_match.get('difficulty', 'Medium') if db_match else 'Medium',
                        'frequency': db_match.get('frequency', 50.0) if db_match else 50.0,
                        'acceptance_rate': db_match.get('acceptance_rate', 0.5) if db_match else 0.5,
                        'topics': ",".join(db_match.get('topics', [])) if db_match and isinstance(db_match.get('topics'), list) else (db_match.get('topics', '') if db_match else ''),
                        'link': db_match.get('link', f'https://leetcode.com/problems/{slug}') if db_match else f'https://leetcode.com/problems/{slug}'
                    }
                    found_in_msg.append(item)
            if len(found_in_msg) >= 3:
                return found_in_msg
        return []

    def retrieve_with_meta(self, query: str, limit: Optional[int] = None, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        """Parses query with history and returns retrieved matching problems + total dataset metadata."""
        import re
        is_offline = self.embedder.is_offline if self.embedder else True
        extra_companies = list(self.company_map.values())
        fallback_params = self.query_parser.fallback_parse_query(
            query, history=history, extra_companies=extra_companies
        )

        parsed_params = None
        if not is_offline:
            try:
                parsed_params = self.query_parser.parse_query(query, chat_history=history)
            except Exception as e:
                print(f"[Retriever] Query parser API failed: {e}. Falling back to regex parser.")
                is_offline = True

        if not parsed_params:
            parsed_params = fallback_params

        q_lower = query.lower()
        is_pagination_query = bool(re.search(r'\b(next|more)\b', q_lower)) or bool(
            re.search(r'\b(?:from\s+)?(\d+)\s*(?:to|\-)\s*(\d+)\b', q_lower)
        )

        # Ensure follow-up pagination inherits missing filters and never resets to index 1
        if is_pagination_query:
            if not parsed_params.company and fallback_params.company:
                parsed_params.company = fallback_params.company
            if not parsed_params.topic and fallback_params.topic:
                parsed_params.topic = fallback_params.topic
            if not parsed_params.difficulty and fallback_params.difficulty:
                parsed_params.difficulty = fallback_params.difficulty
            if not parsed_params.timeframe and fallback_params.timeframe:
                parsed_params.timeframe = fallback_params.timeframe
            if not parsed_params.sort_by:
                parsed_params.sort_by = fallback_params.sort_by or "frequency"
            if not parsed_params.batch_count and fallback_params.batch_count:
                parsed_params.batch_count = fallback_params.batch_count
            if not re.search(r'\b(?:from\s+)?(\d+)\s*(?:to|\-)\s*(\d+)\b', q_lower):
                if not parsed_params.batch_start_index or parsed_params.batch_start_index <= 1:
                    parsed_params.batch_start_index = self._infer_next_start_index(history)

        if parsed_params.company:
            comp_lower = parsed_params.company.lower()
            if comp_lower in self.company_map:
                parsed_params.company = self.company_map[comp_lower]

        search_limit = limit if limit is not None else (parsed_params.batch_count or parsed_params.limit)
        if parsed_params.wants_all:
            search_limit = 250

        start_idx = max(1, parsed_params.batch_start_index or 1)
        wants_non_dsa = any(w in q_lower for w in ["sql", "database", "pandas", "dataframe", "javascript", "js", "db", "shell", "concurrency"])

        # Check if conversation history has a custom problem list stored
        custom_list = self.extract_custom_list_from_history(history)
        if custom_list and (parsed_params.batch_count or "solution" in q_lower or "algo" in q_lower or "one by one" in q_lower or "explain" in q_lower or "next" in q_lower or "give" in q_lower):
            custom_start = parsed_params.batch_start_index or 1
            if "next" in q_lower and (not parsed_params.batch_start_index or parsed_params.batch_start_index <= 1):
                custom_start = self._infer_next_start_index(history)

            count = parsed_params.batch_count or 10
            end_idx = custom_start - 1 + count
            sliced_items = custom_list[custom_start - 1 : end_idx]

            diff_counts = {}
            topic_counts = {}
            for r in sliced_items:
                d = r.get("difficulty", "Medium")
                diff_counts[d] = diff_counts.get(d, 0) + 1
                t_list = [t.strip() for t in r.get("topics", "").split(",") if t.strip()]
                for t in t_list:
                    topic_counts[t] = topic_counts.get(t, 0) + 1

            print(f"[Retriever] Custom memory list active: serving items {custom_start} to {custom_start - 1 + len(sliced_items)} of {len(custom_list)}.")
            return {
                "results": sliced_items,
                "total_count": len(custom_list),
                "parsed_params": parsed_params,
                "difficulty_breakdown": diff_counts,
                "topic_breakdown": topic_counts,
                "is_custom_batch": True,
                "batch_start": custom_start,
                "batch_end": custom_start - 1 + len(sliced_items)
            }

        db_count = 0
        try:
            if self.db and self.db.collection:
                db_count = self.db.collection.count()
        except Exception:
            db_count = 0

        if is_offline or db_count == 0:
            res_meta = self.retrieve_offline(parsed_params, search_limit, wants_non_dsa=wants_non_dsa, start_index=start_idx)
            res_meta["parsed_params"] = parsed_params
            return res_meta

        print(f"\n[Retriever] Parsed Query with Meta: {parsed_params}")
        
        filters = {}
        if parsed_params.company:
            filters["company"] = parsed_params.company
        if parsed_params.difficulty:
            diff_list = [d.strip().capitalize() for d in parsed_params.difficulty.split(",") if d.strip()]
            if len(diff_list) > 1:
                filters["difficulty"] = {"$in": diff_list}
            else:
                filters["difficulty"] = diff_list[0]

        target_timeframe = parsed_params.timeframe
        valid_timeframes = [target_timeframe] if target_timeframe else []
        if target_timeframe == "3 months":
            valid_timeframes = ["30 days", "3 months"]
        elif target_timeframe == "6 months":
            valid_timeframes = ["30 days", "3 months", "6 months"]
            
        if target_timeframe:
            filters["timeframe"] = {"$in": valid_timeframes}

        sq_clean = parsed_params.semantic_query.lower().strip()
        for noise in ["give me", "show me", "question", "questions", "leetcode", "problem", "problems", "numbers", "number", "top", "list", "of", "on", "for"]:
            sq_clean = sq_clean.replace(noise, "")
        sq_clean = sq_clean.strip()
        
        is_pure_structural = (
            parsed_params.sort_by in ["frequency", "acceptance_rate"] 
            and (sq_clean == "" or len(sq_clean) < 3)
        )
        
        # Always fetch broad candidate pool from DB to compute exact total_matching_count
        raw_records = self.db.get_all_records(filters=filters, limit=15000)
        processed_results = []
        target_topic = parsed_params.topic.lower() if parsed_params.topic else None
        norm_target_topic = target_topic.replace("-", " ") if target_topic else None
        query_words = self._extract_title_keywords(parsed_params.semantic_query)
        
        for res in raw_records:
            metadata = res["metadata"]
            topics_str = metadata.get("topics", "")
            topics_list = [t.strip().lower() for t in topics_str.split(",") if t.strip()]
            norm_topics_list = [t.replace("-", " ") for t in topics_list]
            frequency = float(metadata.get("frequency", 0.0))
            
            if norm_target_topic:
                topic_match = False
                for t in norm_topics_list:
                    if norm_target_topic in t or t in norm_target_topic:
                        topic_match = True
                        break
                if not topic_match:
                    continue
            
            if not wants_non_dsa and not self.is_dsa_problem(metadata.get("title", ""), metadata.get("slug", ""), topics_list):
                continue
                
            if parsed_params.difficulty:
                diff_list = [d.strip().lower() for d in parsed_params.difficulty.split(",") if d.strip()]
                if metadata.get("difficulty", "").lower() not in diff_list:
                    continue
                
            if target_timeframe:
                p_timeframe = metadata.get("timeframe", "6+ months")
                if p_timeframe not in valid_timeframes:
                    continue

            title = metadata.get("title", "Unknown")
            keyword_score = self._compute_title_match_score(title, query_words)
            if (
                not parsed_params.company
                and not norm_target_topic
                and query_words
                and not parsed_params.wants_all
                and not parsed_params.is_count_query
                and parsed_params.sort_by is None
                and keyword_score == 0.0
            ):
                continue

            freq_boost = (frequency / 100.0) * 0.5
            score_val = (
                frequency if parsed_params.sort_by == "frequency"
                else metadata.get("acceptance_rate", 0.0) if parsed_params.sort_by == "acceptance_rate"
                else (keyword_score + freq_boost)
            )

            processed_results.append({
                "id": res["id"],
                "title": title,
                "company": metadata.get("company", "Unknown"),
                "difficulty": metadata.get("difficulty", "Medium"),
                "frequency": frequency,
                "acceptance_rate": metadata.get("acceptance_rate", 0.0),
                "timeframe": metadata.get("timeframe", "6+ months"),
                "topics": topics_str,
                "link": metadata.get("link", ""),
                "document": res.get("document", ""),
                "score": score_val
            })

        # Deduplicate by title when no specific company filter was requested
        if not parsed_params.company:
            dedup = {}
            for r in processed_results:
                t_key = r["title"].strip().lower()
                existing = dedup.get(t_key)
                if not existing or (r["score"], r["frequency"]) > (existing["score"], existing["frequency"]):
                    dedup[t_key] = r
            processed_results = list(dedup.values())
        
        total_matching_count = len(processed_results)
        diff_counts = {}
        topic_counts = {}
        for r in processed_results:
            d = r.get("difficulty", "Medium")
            diff_counts[d] = diff_counts.get(d, 0) + 1
            t_list = [t.strip() for t in r.get("topics", "").split(",") if t.strip()]
            for t in t_list:
                topic_counts[t] = topic_counts.get(t, 0) + 1

        if parsed_params.sort_by == "frequency":
            processed_results.sort(key=lambda x: (x["frequency"], x["acceptance_rate"], x["title"]), reverse=True)
        elif parsed_params.sort_by == "acceptance_rate":
            processed_results.sort(key=lambda x: (x["acceptance_rate"], x["frequency"], x["title"]), reverse=True)
        else:
            processed_results.sort(key=lambda x: (x["score"], x["frequency"], x["title"]), reverse=True)

        effective_limit = total_matching_count if parsed_params.wants_all else min(search_limit, max(0, total_matching_count - (start_idx - 1)))
        final_results = processed_results[start_idx - 1 : start_idx - 1 + effective_limit]

        print(f"[Retriever] Total matching: {total_matching_count}, returning items {start_idx}..{start_idx - 1 + len(final_results)}.")
        return {
            "results": final_results,
            "total_count": total_matching_count,
            "parsed_params": parsed_params,
            "difficulty_breakdown": diff_counts,
            "topic_breakdown": topic_counts,
            "batch_start": start_idx,
            "batch_end": start_idx - 1 + len(final_results)
        }

if __name__ == "__main__":
    emb_mgr = EmbeddingManager()
    chroma_mgr = ChromaManager()
    retriever = LeetCodeRetriever(emb_mgr, chroma_mgr)
    test_results = retriever.retrieve_with_meta("Google Hard Graph questions")
    for r in test_results.get("results", []):
        print(f"- {r['company']} | {r['title']} ({r['difficulty']})")
