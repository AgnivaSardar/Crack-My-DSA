import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.append(str(Path(__file__).resolve().parent.parent))

from embeddings.embed_data import EmbeddingManager
from vectorstore.chroma_manager import ChromaManager
from rag.query_parser import QueryParser
from rag.retriever import LeetCodeRetriever
from rag.generator import LeetCodeGenerator
from fastapi.testclient import TestClient
from api.app import app


class TestChatAndRAGEdgeCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.emb = EmbeddingManager()
        cls.emb.is_offline = True  # Deterministic offline parser tests first
        cls.chroma = ChromaManager()
        cls.retriever = LeetCodeRetriever(cls.emb, cls.chroma)
        cls.parser = cls.retriever.query_parser
        cls.generator = LeetCodeGenerator()
        cls.generator.is_offline_mode = True
        cls.extra_companies = list(cls.retriever.company_map.values())

    def test_01_search_and_multi_page_pagination(self):
        """Search Amazon | Array then chain 'give next 10', 'give next 10', 'next 15', 'show more'."""
        q1 = "give top questions for Amazon on Array (focusing strictly at Amazon and rated Easy, Medium, Hard and about Array)"
        d1 = "Search: Amazon | Array | Difficulty: Easy, Medium, Hard | Recency: All Time"

        m1 = self.retriever.retrieve_with_meta(q1, history=[])
        res1 = m1["results"]
        self.assertEqual(len(res1), 10)
        self.assertEqual(m1["batch_start"], 1)
        self.assertEqual(m1["batch_end"], 10)
        self.assertGreater(m1["total_count"], 100)

        ans1 = self.generator.generate_response(
            q1, res1, batch_start=1, batch_end=10, total_matching_count=m1["total_count"]
        )
        history = [{"role": "user", "content": d1}, {"role": "assistant", "content": ans1}]

        # Page 2: give next 10 -> 11..20
        m2 = self.retriever.retrieve_with_meta("give next 10", history=history)
        res2 = m2["results"]
        self.assertEqual(len(res2), 10)
        self.assertEqual(m2["batch_start"], 11)
        self.assertEqual(m2["batch_end"], 20)
        self.assertEqual(m2["parsed_params"].company, "Amazon")
        self.assertEqual(m2["parsed_params"].topic, "Array")
        self.assertTrue({r["title"] for r in res1}.isdisjoint({r["title"] for r in res2}))

        ans2 = self.generator.generate_response(
            "give next 10", res2, chat_history=history, batch_start=11, batch_end=20, total_matching_count=m2["total_count"]
        )
        self.assertIn("#11 to #20", ans2)
        history.extend([{"role": "user", "content": "give next 10"}, {"role": "assistant", "content": ans2}])

        # Page 3: give next 10 -> 21..30
        m3 = self.retriever.retrieve_with_meta("give next 10", history=history)
        res3 = m3["results"]
        self.assertEqual(len(res3), 10)
        self.assertEqual(m3["batch_start"], 21)
        self.assertEqual(m3["batch_end"], 30)
        self.assertTrue({r["title"] for r in res2}.isdisjoint({r["title"] for r in res3}))

        ans3 = self.generator.generate_response(
            "give next 10", res3, chat_history=history, batch_start=21, batch_end=30, total_matching_count=m3["total_count"]
        )
        history.extend([{"role": "user", "content": "give next 10"}, {"role": "assistant", "content": ans3}])

        # Page 4: next 15 -> 31..45
        m4 = self.retriever.retrieve_with_meta("next 15", history=history)
        self.assertEqual(len(m4["results"]), 15)
        self.assertEqual(m4["batch_start"], 31)
        self.assertEqual(m4["batch_end"], 45)
        self.assertTrue({r["title"] for r in res3}.isdisjoint({r["title"] for r in m4["results"]}))

        ans4 = self.generator.generate_response(
            "next 15", m4["results"], chat_history=history, batch_start=31, batch_end=45, total_matching_count=m4["total_count"]
        )
        history.extend([{"role": "user", "content": "next 15"}, {"role": "assistant", "content": ans4}])

        # Page 5: show more -> 46..55
        m5 = self.retriever.retrieve_with_meta("show more", history=history)
        self.assertEqual(len(m5["results"]), 10)
        self.assertEqual(m5["batch_start"], 46)
        self.assertEqual(m5["batch_end"], 55)

    def test_02_explicit_range_and_out_of_bounds_pagination(self):
        """Explicit ranges like '11 to 20' and past-end pagination work cleanly."""
        history = [
            {"role": "user", "content": "Search: Zoho | Dynamic Programming | Difficulty: Hard | Recency: All Time"},
            {"role": "assistant", "content": "| #1 | Sample | Hard | 50.0% |"}
        ]
        m_range = self.retriever.retrieve_with_meta("11 to 20", history=history)
        self.assertEqual(m_range["batch_start"], 11)

        # Past end of Zoho Hard DP (usually < 50 problems)
        m_past = self.retriever.retrieve_with_meta("1000 to 1010", history=history)
        self.assertEqual(m_past["results"], [])
        ans_past = self.generator.generate_response(
            "1000 to 1010",
            m_past["results"],
            batch_start=m_past["batch_start"],
            total_matching_count=m_past["total_count"]
        )
        if m_past["total_count"] > 0:
            self.assertIn("End of Matching Questions", ans_past)

    def test_03_filter_switch_resets_pagination_and_company_switch_does_not_leak(self):
        """Switching difficulty or company resets start_index to 1 and does not leak old filters."""
        d1 = "Search: Amazon | Array | Difficulty: Easy, Medium, Hard | Recency: All Time"
        ans1 = "| #1 | Two Sum | Easy | 100.0% |\n| #2 | 3sum | Medium | 78.7% |"
        history = [
            {"role": "user", "content": d1},
            {"role": "assistant", "content": ans1},
            {"role": "user", "content": "give next 10"},
            {"role": "assistant", "content": "Showing questions **#11 to #20** out of 1092\n| #11 | Longest Common Prefix | Easy | 70.0% |"}
        ]

        # Switch to Hard only -> must start at 1 and return only Hard problems
        m_hard = self.retriever.retrieve_with_meta("only hard ones", history=history)
        self.assertEqual(m_hard["batch_start"], 1)
        self.assertEqual(m_hard["parsed_params"].company, "Amazon")
        self.assertEqual(m_hard["parsed_params"].topic, "Array")
        self.assertTrue(all(r["difficulty"] == "Hard" for r in m_hard["results"]))

        # Switch company to Google DP -> must not inherit Amazon or Array
        m_google = self.retriever.retrieve_with_meta("Google dynamic programming questions", history=history)
        self.assertEqual(m_google["batch_start"], 1)
        self.assertEqual(m_google["parsed_params"].company, "Google")
        self.assertEqual(m_google["parsed_params"].topic, "Dynamic Programming")
        self.assertTrue(all(r["company"] == "Google" for r in m_google["results"]))

    def test_04_what_kind_of_questions_and_count_queries(self):
        """Meta questions like 'what kind of questions', 'topics', 'where do they mostly ask from', and 'how many'."""
        m_kind = self.retriever.retrieve_with_meta("what kind of questions does Amazon ask?")
        self.assertEqual(m_kind["parsed_params"].company, "Amazon")
        self.assertEqual(m_kind["parsed_params"].sort_by, "frequency")
        self.assertGreater(m_kind["total_count"], 500)
        self.assertIn("Array", m_kind["topic_breakdown"])
        ans_kind = self.generator.generate_response(
            "what kind of questions does Amazon ask?",
            m_kind["results"],
            total_matching_count=m_kind["total_count"],
            difficulty_breakdown=m_kind["difficulty_breakdown"],
            topic_breakdown=m_kind["topic_breakdown"]
        )
        self.assertIn("Difficulty Breakdown", ans_kind)
        self.assertIn("Top Topics", ans_kind)

        # Follow-up: where do they mostly ask from?
        hist = [
            {"role": "user", "content": "how many questions do you have for Goldman Sachs in database?"},
            {"role": "assistant", "content": "Goldman Sachs has 261 questions."}
        ]
        p_count = self.parser.fallback_parse_query("how many questions do you have for Goldman Sachs in database?", extra_companies=self.extra_companies)
        self.assertTrue(p_count.is_count_query)
        self.assertEqual(p_count.company, "Goldman Sachs")
        self.assertIsNone(p_count.topic)  # 'in database' must NOT parse as topic='Database'

        m_follow = self.retriever.retrieve_with_meta("where do they mostly ask from?", history=hist)
        self.assertEqual(m_follow["parsed_params"].company, "Goldman Sachs")
        self.assertGreater(len(m_follow["topic_breakdown"]), 0)

    def test_05_specific_problem_lookup_and_no_language_obstruction(self):
        """Asking 'how to solve Two Sum' or 'implement LRU Cache' returns exact problem without language gate."""
        for query, expected_title in [
            ("how to solve Two Sum", "Two Sum"),
            ("how to implement LRU Cache in Java", "Lru Cache"),
            ("explain Trapping Rain Water", "Trapping Rain Water"),
        ]:
            m = self.retriever.retrieve_with_meta(query)
            titles = [r["title"] for r in m["results"]]
            self.assertGreater(len(titles), 0, f"No results for {query}")
            self.assertEqual(titles[0].lower(), expected_title.lower(), f"Expected {expected_title} at #1 for '{query}', got {titles[:3]}")
            # Ensure deduplication across companies when no company filter is set
            self.assertEqual(len([t for t in titles if t.lower() == expected_title.lower()]), 1)

        # Ensure generator system instruction does not block with language prompt
        self.assertNotIn("DO NOT output code solutions immediately", self.generator.system_instruction)

    def test_06_topic_variants_and_case_insensitive_companies(self):
        """Union-Find/Union Find, BFS, DFS, BST, and lowercase companies like tcs / goldman sachs work."""
        m_tcs = self.retriever.retrieve_with_meta("tcs array questions")
        self.assertEqual(m_tcs["parsed_params"].company, "tcs")
        self.assertGreater(m_tcs["total_count"], 0)

        m_uf = self.retriever.retrieve_with_meta("Google union find questions")
        self.assertEqual(m_uf["parsed_params"].topic, "Union-Find")
        self.assertGreater(m_uf["total_count"], 0)

        m_bfs = self.retriever.retrieve_with_meta("Amazon bfs questions")
        self.assertEqual(m_bfs["parsed_params"].topic, "Breadth-First Search")
        self.assertGreater(m_bfs["total_count"], 0)

    def test_07_non_dsa_vs_sql_queries(self):
        """SQL/Database problems are excluded by default unless explicitly requested."""
        m_dsa = self.retriever.retrieve_with_meta("Google top questions")
        for r in m_dsa["results"]:
            topics_l = [t.strip().lower() for t in r["topics"].split(",")]
            self.assertNotIn("database", topics_l)

        m_sql = self.retriever.retrieve_with_meta("Google SQL database questions")
        self.assertGreater(m_sql["total_count"], 0)
        self.assertTrue(any("database" in r["topics"].lower() for r in m_sql["results"]))

    def test_08_custom_problem_list_batching(self):
        """Custom pasted problem list supports '1 to 2' and 'give next 2'."""
        custom_msg = (
            "1. Two Sum\n"
            "2. 3Sum\n"
            "3. Merge Intervals\n"
            "4. Number of Islands\n"
            "5. LRU Cache\n"
        )
        history = [{"role": "user", "content": custom_msg}]
        m1 = self.retriever.retrieve_with_meta("explain 1 to 2", history=history)
        self.assertTrue(m1.get("is_custom_batch"))
        self.assertEqual(len(m1["results"]), 2)
        self.assertEqual(m1["batch_start"], 1)
        self.assertEqual(m1["batch_end"], 2)

        history.append({"role": "assistant", "content": "Showing items 1 to 2:\n1. LC #1 Two Sum\n2. LC #2 3Sum"})
        m2 = self.retriever.retrieve_with_meta("give next 2", history=history)
        self.assertTrue(m2.get("is_custom_batch"))
        self.assertEqual(len(m2["results"]), 2)
        self.assertEqual(m2["batch_start"], 3)
        self.assertEqual(m2["batch_end"], 4)

    def test_09_empty_and_nonexistent_queries(self):
        """Non-existent companies/topics and punctuation queries never crash."""
        m_none = self.retriever.retrieve_with_meta("NonExistentCorpXYZ Hard QuantumSort questions")
        self.assertEqual(m_none["results"], [])
        self.assertEqual(m_none["total_count"], 0)
        ans_none = self.generator.generate_response("NonExistentCorpXYZ Hard QuantumSort questions", [])
        self.assertIn("No problems retrieved", ans_none)

        m_punct = self.retriever.retrieve_with_meta("???")
        self.assertIsInstance(m_punct["results"], list)

    def test_10_chromadb_path_pagination_and_title_lookup(self):
        """Verify ChromaDB retrieval path (non-offline) supports pagination and title matching."""
        if self.chroma.collection.count() == 0:
            self.skipTest("ChromaDB collection is empty locally")

        # Temporarily simulate online embedder with deterministic fallback parser
        emb_online = EmbeddingManager()
        emb_online.is_offline = False
        ret = LeetCodeRetriever(emb_online, self.chroma)

        with patch.object(ret.query_parser, "parse_query", side_effect=lambda q, chat_history=None: ret.query_parser.fallback_parse_query(q, chat_history, extra_companies=self.extra_companies)):
            q1 = "give top questions for Amazon on Array"
            m1 = ret.retrieve_with_meta(q1, history=[])
            self.assertEqual(len(m1["results"]), 10)
            self.assertEqual(m1["batch_start"], 1)

            ans1 = "\n".join(f"| #{i+1} | {x['title']} | {x['difficulty']} | {x['frequency']} | {x['topics']} |" for i, x in enumerate(m1["results"]))
            m2 = ret.retrieve_with_meta("give next 10", history=[
                {"role": "user", "content": "Search: Amazon | Array | Difficulty: Easy, Medium, Hard | Recency: All Time"},
                {"role": "assistant", "content": ans1}
            ])
            self.assertEqual(len(m2["results"]), 10)
            self.assertEqual(m2["batch_start"], 11)
            self.assertTrue({r["title"] for r in m1["results"]}.isdisjoint({r["title"] for r in m2["results"]}))

            m_title = ret.retrieve_with_meta("how to solve Two Sum", history=[])
            self.assertEqual(m_title["results"][0]["title"].lower(), "two sum")

    def test_11_fastapi_endpoints_and_edge_cases(self):
        """End-to-end FastAPI TestClient checks for empty query, pagination, stats, metadata, and code runner."""
        with TestClient(app) as client:
            r_health = client.get("/")
            self.assertEqual(r_health.status_code, 200)
            self.assertEqual(r_health.json()["status"], "online")

            r_empty = client.post("/api/query", json={"query": "   ", "history": []})
            self.assertEqual(r_empty.status_code, 200)
            self.assertEqual(r_empty.json()["retrieved_questions"], [])

            r_meta = client.get("/api/metadata")
            self.assertEqual(r_meta.status_code, 200)
            meta = r_meta.json()
            self.assertIn("Amazon", meta["companies"])
            self.assertIn("Array", meta["topics"])
            self.assertIn("Array", meta["company_topics"].get("Amazon", []))

            # Code runner edge cases: valid Python + syntax error
            r_py = client.post("/api/dsa/run_code", json={
                "language": "python",
                "code": "print(int(input()) * 2)",
                "stdin": "21",
                "problem_title": "Custom Playground"
            })
            self.assertEqual(r_py.status_code, 200)
            self.assertEqual(r_py.json()["status"], "Success")
            self.assertIn("42", r_py.json()["stdout"])

            r_err = client.post("/api/dsa/run_code", json={
                "language": "python",
                "code": "def broken(:",
                "stdin": "",
                "problem_title": "Custom Playground"
            })
            self.assertEqual(r_err.status_code, 200)
            self.assertNotEqual(r_err.json()["status"], "Success")

    def test_12_db_reuse_bulk_sessions_and_metadata_cache(self):
        """Verify ChatDatabaseManager reuses connections, bulk-fetches sessions, and /metadata caches + gzips."""
        import tempfile, time
        import vectorstore.chat_db as chat_db_mod
        from vectorstore.chat_db import ChatDatabaseManager

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_db_file = chat_db_mod.DB_FILE
            try:
                chat_db_mod.DB_FILE = Path(tmpdir) / "test_perf.db"
                with patch.dict("os.environ", {"DIRECT_URL": "", "DATABASE_URL": ""}):
                    db1 = ChatDatabaseManager()
                    db2 = ChatDatabaseManager()
                    self.assertIs(db1.conn, db2.conn)

                    # Save multiple sessions & verify bulk fetch
                    for i in range(5):
                        db1.save_session(
                            session_id=f"s_{i}",
                            user_email="perf@example.com",
                            title=f"Session {i}",
                            messages=[{"role": "user", "content": f"Q{i}"}, {"role": "assistant", "content": f"A{i}"}],
                            last_references=[]
                        )
                    sessions = db2.get_user_sessions("perf@example.com")
                    self.assertEqual(len(sessions), 5)
                    for i in range(5):
                        self.assertEqual(len(sessions[f"s_{i}"]["messages"]), 2)
                        self.assertEqual(sessions[f"s_{i}"]["messages"][0]["content"], f"Q{i}")
            finally:
                # Close thread-local sqlite conn so TempDirectory cleans up cleanly on Windows
                sq_info = getattr(chat_db_mod._thread_local, "sqlite_conn_info", None)
                if sq_info and sq_info[1]:
                    try:
                        sq_info[1].close()
                    except Exception:
                        pass
                    chat_db_mod._thread_local.sqlite_conn_info = None
                chat_db_mod.DB_FILE = orig_db_file

        # Verify /api/metadata caching + gzip
        with TestClient(app) as client:
            t0 = time.time()
            r1 = client.get("/api/metadata", headers={"Accept-Encoding": "gzip"})
            r2 = client.get("/api/metadata", headers={"Accept-Encoding": "gzip"})
            elapsed = time.time() - t0
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r1.headers.get("content-encoding"), "gzip")
            self.assertLess(elapsed, 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
