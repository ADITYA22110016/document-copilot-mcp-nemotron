def test_add_and_search_roundtrip(isolated_vector_store):
    vs = isolated_vector_store
    vs.add_chunks(doc_id="doc1", source="apples.txt", chunks=["Apples are red.", "Apples grow on trees."])

    results = vs.search("apples", top_k=5)
    assert len(results) == 2
    assert {r.doc_id for r in results} == {"doc1"}
    assert {r.source for r in results} == {"apples.txt"}
    assert {r.chunk_index for r in results} == {0, 1}


def test_search_empty_store_returns_no_results(isolated_vector_store):
    assert isolated_vector_store.search("anything") == []


def test_list_documents_groups_by_doc_id(isolated_vector_store):
    vs = isolated_vector_store
    vs.add_chunks(doc_id="doc1", source="a.txt", chunks=["chunk a1", "chunk a2"])
    vs.add_chunks(doc_id="doc2", source="b.txt", chunks=["chunk b1"])

    docs = vs.list_documents()
    assert len(docs) == 2
    by_id = {d["doc_id"]: d for d in docs}
    assert by_id["doc1"]["chunk_count"] == 2
    assert by_id["doc1"]["source"] == "a.txt"
    assert by_id["doc2"]["chunk_count"] == 1


def test_delete_document_removes_only_its_chunks(isolated_vector_store):
    vs = isolated_vector_store
    vs.add_chunks(doc_id="doc1", source="a.txt", chunks=["a1", "a2"])
    vs.add_chunks(doc_id="doc2", source="b.txt", chunks=["b1"])

    removed = vs.delete_document("doc1")
    assert removed == 2

    remaining = vs.list_documents()
    assert len(remaining) == 1
    assert remaining[0]["doc_id"] == "doc2"


def test_delete_unknown_document_removes_nothing(isolated_vector_store):
    vs = isolated_vector_store
    vs.add_chunks(doc_id="doc1", source="a.txt", chunks=["a1"])
    assert vs.delete_document("does-not-exist") == 0
    assert len(vs.list_documents()) == 1


def test_add_chunks_with_empty_list_is_noop(isolated_vector_store):
    assert isolated_vector_store.add_chunks(doc_id="doc1", source="a.txt", chunks=[]) == 0
