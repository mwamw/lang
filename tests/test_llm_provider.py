from offergraph.agents.llm import HeuristicLLM, get_llm_provider


def test_tests_use_heuristic_llm_provider():
    assert isinstance(get_llm_provider(), HeuristicLLM)

