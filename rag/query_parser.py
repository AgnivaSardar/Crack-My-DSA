from pydantic import BaseModel, Field
from typing import Optional, List, Dict
import sys
import re
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
from llm.gemini_client import GeminiClient

class QueryParameters(BaseModel):
    company: Optional[str] = Field(
        default=None, 
        description="The company name if mentioned or implied by conversation history (e.g., 'Google', 'Amazon', 'Meta', 'Microsoft', 'Uber', 'Apple', 'Goldman Sachs'). Match exact capitalization. Set to null if not mentioned or active."
    )
    difficulty: Optional[str] = Field(
        default=None, 
        description="The difficulty rating if mentioned or implied. Must be exactly 'Easy', 'Medium', or 'Hard' (or comma-separated if multiple). Set to null if not specified."
    )
    topic: Optional[str] = Field(
        default=None, 
        description="The specific algorithm/data structure topic if mentioned (e.g., 'Dynamic Programming', 'Graph', 'Binary Search', 'Array', 'Hash Table', 'Tree', 'Stack', 'Two Pointers'). DO NOT set to 'Database' for phrases like 'in database' or 'in the database' (those refer to storage, not problem topic). Set to null if not specified."
    )
    semantic_query: str = Field(
        description="The core semantic intent of the query, stripped of company names, difficulty levels, and dataset location phrases."
    )
    limit: int = Field(
        default=10, 
        description="The number of questions requested (e.g. 'Top 20' -> 20). If 'all', 'retrieve all', 'show all', default to 250."
    )
    sort_by: Optional[str] = Field(
        default=None,
        description="The property to sort results by. Must be 'frequency' if the user asks for 'top', 'popular', 'most frequent'. Must be 'acceptance_rate' if user asks for 'easiest', 'acceptance rate'. Set to null if no preference."
    )
    timeframe: Optional[str] = Field(
        default=None,
        description="The timeframe requested if mentioned. Must be '30 days', '3 months', '6 months', or null."
    )
    is_count_query: bool = Field(
        default=False,
        description="Set to true if the user asks 'how many', 'total count', 'count of questions', 'how many problems exist', etc."
    )
    wants_all: bool = Field(
        default=False,
        description="Set to true if the user explicitly asks for 'all', 'retrieve all', 'show all', 'all questions', 'everything', 'all in database'."
    )
    wants_one_by_one: bool = Field(
        default=False,
        description="Set to true if the user explicitly asks to 'explain one by one', 'explain each', 'step by step explanation for each', 'one by one', 'explain one after another'."
    )
    batch_start_index: Optional[int] = Field(
        default=None,
        description="The 1-based starting problem index when requesting paginated results or batches (e.g. '1 to 10' -> 1, 'give next 10' after 10 items -> 11, 'next 15' after 10 items -> 11)."
    )
    batch_count: Optional[int] = Field(
        default=None,
        description="The number of problems requested in a page/batch (e.g. 'give next 10' -> 10, '10 by 10' -> 10, 'next 15' -> 15, 'next 20' -> 20)."
    )

class QueryParser:
    def __init__(self):
        self.llm_client = GeminiClient()
        self.system_instruction = (
            "You are an expert search engine query parser for a coding interview database.\n"
            "Your task is to analyze user queries and extract filters for company, difficulty, topic, "
            "limit, sort_by, timeframe, is_count_query, wants_all, wants_one_by_one, batch_start_index, and batch_count, and extract the remaining semantic query.\n\n"
            "CRITICAL DIRECTIVES:\n"
            "1. Location phrases like 'in database', 'in the database', 'in your database', 'in main database', 'in dataset', 'in total' refer to system storage location. DO NOT parse them as topic='Database'. Set topic='Database' ONLY if the user specifically asks about SQL/Database topic problems (e.g. 'SQL database questions', 'database design problems').\n"
            "2. If conversation history is provided, check if the current query is a short follow-up (e.g. 'topics', 'how many', 'show all', 'hard ones', 'where do they ask from', 'give next 10', 'next 10', 'more'). Inherit ALL active filters (company, topic, difficulty, timeframe, sort_by) from previous conversation turns (including structured 'Search: Company | Topic | Difficulty: ... | Recency: ...' messages).\n"
            "3. PAGINATION ('give next 10', 'next 10', 'next 15', '11 to 20', 'show more'): Set batch_count to the requested number (default 10), limit to batch_count, and batch_start_index to the 1-based next starting index based on how many problems were already listed in the preceding assistant response(s) (e.g. if 10 problems were shown, 'give next 10' sets batch_start_index = 11, batch_count = 10). Do NOT set wants_one_by_one = true just for 'next 10' or 'give next 10'.\n"
            "4. If the user asks 'how many', 'total count', 'how many questions', set is_count_query = true.\n"
            "5. If the user asks for 'all', 'retrieve all', 'show all', 'all questions', 'all of them', set wants_all = true and limit = 250.\n"
            "6. If the user asks to 'explain one by one', 'explain each', 'one by one', set wants_one_by_one = true.\n"
            "Be precise. Set unused filters to null."
        )

    def _extract_filters_from_text(self, text: str, companies_list: List[str]) -> Dict[str, Optional[str]]:
        """Extracts company, topic, difficulty, and timeframe from a single message string."""
        clean_q = re.sub(r'\b(in|from|the|ur|your|main)\s+(database|dataset|db|system|collection)\b', '', text.lower()).strip()

        company = None
        for comp_name in companies_list:
            if re.search(rf'\b{re.escape(comp_name.lower())}\b', clean_q):
                company = comp_name
                break

        found_diffs = []
        if re.search(r'\beasy\b', clean_q):
            found_diffs.append("Easy")
        if re.search(r'\bmedium\b', clean_q):
            found_diffs.append("Medium")
        if re.search(r'\bhard\b', clean_q):
            found_diffs.append("Hard")
        difficulty = ",".join(found_diffs) if 0 < len(found_diffs) < 3 else None

        topics_map = {
            "backtracking": "Backtracking",
            "graph theory": "Graph",
            "graph": "Graph",
            "dynamic programming": "Dynamic Programming",
            "dp": "Dynamic Programming",
            "array": "Array",
            "arrays": "Array",
            "string": "String",
            "strings": "String",
            "binary search tree": "Binary Search Tree",
            "bst": "Binary Search Tree",
            "binary tree": "Binary Tree",
            "tree": "Tree",
            "trees": "Tree",
            "hash table": "Hash Table",
            "hashmap": "Hash Table",
            "hashing": "Hash Table",
            "binary search": "Binary Search",
            "sliding window": "Sliding Window",
            "two pointers": "Two Pointers",
            "monotonic stack": "Monotonic Stack",
            "stack": "Stack",
            "recursion": "Recursion",
            "linked list": "Linked List",
            "bit manipulation": "Bit Manipulation",
            "trie": "Trie",
            "matrix": "Matrix",
            "heap": "Heap (Priority Queue)",
            "priority queue": "Heap (Priority Queue)",
            "greedy": "Greedy",
            "sorting": "Sorting",
            "math": "Math",
            "breadth-first search": "Breadth-First Search",
            "bfs": "Breadth-First Search",
            "depth-first search": "Depth-First Search",
            "dfs": "Depth-First Search",
            "union-find": "Union-Find",
            "union find": "Union-Find",
            "topological sort": "Topological Sort",
            "prefix sum": "Prefix Sum",
            "segment tree": "Segment Tree",
            "design": "Design",
            "database": "Database",
            "sql": "Database",
        }
        found_topics = []
        for k, v in topics_map.items():
            if re.search(rf'\b{re.escape(k)}\b', clean_q):
                if v not in found_topics:
                    found_topics.append(v)
        topic = found_topics[0] if len(found_topics) == 1 else None

        timeframe = None
        if "30 days" in clean_q or "last month" in clean_q:
            timeframe = "30 days"
        elif "3 months" in clean_q or "last 3 months" in clean_q:
            timeframe = "3 months"
        elif "6 months" in clean_q or "last 6 months" in clean_q:
            timeframe = "6 months"
        elif "recent" in clean_q or "recently" in clean_q:
            timeframe = "3 months"

        return {
            "company": company,
            "difficulty": difficulty,
            "topic": topic,
            "timeframe": timeframe,
        }

    def fallback_parse_query(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        extra_companies: Optional[List[str]] = None
    ) -> QueryParameters:
        """Lightweight offline regex parser to extract filters without calling LLM."""
        q_lower = query.lower()
        clean_q = re.sub(r'\b(in|from|the|ur|your|main)\s+(database|dataset|db|system|collection)\b', '', q_lower).strip()

        default_companies = [
            "Goldman Sachs", "Google", "Amazon", "Meta", "Microsoft", "Uber",
            "Apple", "Netflix", "Bloomberg", "TikTok", "Oracle", "Salesforce",
            "Zoho", "Adobe", "LinkedIn", "Twitter", "Walmart"
        ]
        companies = list(dict.fromkeys((extra_companies or []) + default_companies))
        # Sort longest first so multi-word company names match before substrings
        companies.sort(key=len, reverse=True)

        current_filters = self._extract_filters_from_text(query, companies)
        company = current_filters["company"]
        difficulty = current_filters["difficulty"]
        topic = current_filters["topic"]
        timeframe = current_filters["timeframe"]

        is_pagination_query = bool(re.search(r'\b(next|more|previous|prev)\b', clean_q)) or bool(
            re.search(r'\b(?:from\s+)?(\d+)\s*(?:to|\-)\s*(\d+)\b', clean_q)
        )

        # Inherit missing active filters from recent user/assistant history for follow-ups
        if history:
            for msg in reversed(history[-8:]):
                content = msg.get("content", "")
                if not content:
                    continue
                hist_filters = self._extract_filters_from_text(content, companies)
                # Stop inheriting older filters once we cross a different explicit company context
                if company and hist_filters["company"] and hist_filters["company"].lower() != company.lower():
                    break
                if not company and hist_filters["company"]:
                    company = hist_filters["company"]
                # Only inherit topic/difficulty/timeframe if user didn't specify a brand-new company
                if not current_filters["company"] or is_pagination_query:
                    if not topic and hist_filters["topic"] and msg.get("role") == "user":
                        topic = hist_filters["topic"]
                    if not difficulty and hist_filters["difficulty"] and msg.get("role") == "user" and not re.search(r'\b(easy|medium|hard)\b', clean_q):
                        difficulty = hist_filters["difficulty"]
                    if not timeframe and hist_filters["timeframe"] and msg.get("role") == "user":
                        timeframe = hist_filters["timeframe"]

        wants_all = any(w in clean_q for w in ["retrieve all", "show all", "all questions", "all of them", "everything", "all in database", "all problems", "get all"]) or (clean_q.strip() == "all")
        is_count_query = any(w in clean_q for w in ["how many", "total count", "count of", "number of questions", "how many questions", "how many problems"])
        wants_one_by_one = any(w in clean_q for w in ["one by one", "explain each", "explain one by one", "step by step", "each question", "each problem"])

        if wants_all and timeframe == "3 months" and "3 months" not in clean_q:
            timeframe = None

        limit = 250 if wants_all else 10
        limit_match = re.search(r'\b(top|get|show|next|give)\s+(\d+)\b', clean_q)
        if limit_match and not wants_all:
            limit = int(limit_match.group(2))

        # Parse custom batch ranges & pagination counts (e.g. "1 to 10", "give next 10", "next 15", "11 to 25")
        batch_start_index = None
        batch_count = None

        range_match = re.search(r'\b(?:from\s+)?(\d+)\s*(?:to|\-)\s*(\d+)\b', clean_q)
        if range_match:
            batch_start_index = int(range_match.group(1))
            end_idx = int(range_match.group(2))
            batch_count = max(1, end_idx - batch_start_index + 1)
            limit = batch_count
        elif "10 by 10" in clean_q or "first 10" in clean_q:
            batch_start_index = 1
            batch_count = 10
        elif is_pagination_query:
            num_match = re.search(r'\b(?:next|give|show|more)?\s*(\d+)\b', clean_q)
            batch_count = int(num_match.group(1)) if num_match else 10
            limit = batch_count
            batch_start_index = None
        else:
            num_match = re.search(r'\b(?:first|give|explain|show|algo)\s+(\d+)\b', clean_q)
            if num_match:
                found_num = int(num_match.group(1))
                if found_num in [5, 10, 15, 20, 25, 30, 40, 50]:
                    batch_count = found_num
                    batch_start_index = 1

        sort_by = None
        if any(w in clean_q for w in ["top", "popular", "most frequent", "frequent", "frequency", "what kind", "mostly ask", "topics"]) or is_pagination_query:
            sort_by = "frequency"
        elif any(w in clean_q for w in ["acceptance", "easiest"]):
            sort_by = "acceptance_rate"

        return QueryParameters(
            company=company,
            difficulty=difficulty,
            topic=topic,
            semantic_query=query,
            limit=limit,
            sort_by=sort_by,
            timeframe=timeframe,
            is_count_query=is_count_query,
            wants_all=wants_all,
            wants_one_by_one=wants_one_by_one,
            batch_start_index=batch_start_index,
            batch_count=batch_count
        )

    def parse_query(self, user_query: str, chat_history: Optional[List[Dict[str, str]]] = None) -> QueryParameters:
        """Parses a user query in context of chat history and returns structured query parameters."""
        prompt = ""
        if chat_history:
            prompt += "Recent Conversation History:\n"
            for msg in chat_history[-6:]:
                role = "Candidate" if msg.get("role") == "user" else "Coach"
                prompt += f"{role}: {msg.get('content', '')}\n"
            prompt += "\n"

        prompt += f"Current User Search Query: '{user_query}'"
        
        try:
            parsed_params = self.llm_client.generate_structured(
                prompt=prompt,
                response_schema=QueryParameters,
                system_instruction=self.system_instruction
            )
            return parsed_params
        except Exception as e:
            print(f"Error parsing query via LLM: {e}. Falling back to regex parser.")
            return self.fallback_parse_query(user_query, chat_history)

if __name__ == "__main__":
    parser = QueryParser()
    res = parser.parse_query("how many questions do u have for goldman sachs in database")
    print(f"Parsed parameters: {res}")

