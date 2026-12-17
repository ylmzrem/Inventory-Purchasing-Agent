import os
import json
import pytest
from src.tools.schemas import ERP_TOOL_SCHEMAS

from src.agent import PurchasingAgent

TEST_CASES = [
    ("Depoda şu an kaç tane PRD-001 var ve ne kadarı bloke?", "stok_sorgula", {"sku": "PRD-001"}),
    ("2026-11-23 ile 2026-12-07 arasında PRD-002 için ne kadar talep var?", "talep_getir", {"sku": "PRD-002", "end_date": "2026-12-07"}),
    ("PRD-003 için yolda olan açık siparişlerimiz hangileri?", "acik_siparisler", {"sku": "PRD-003"}),
    ("PRD-002 ürününü hangi tedarikçilerden kaça alabiliriz?", "tedarikci_listesi", {"sku": "PRD-002"}),
]


@pytest.mark.skipif(not any(os.getenv(k) for k in ("EVREN_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY")),
                    reason="No live provider key in environment")
@pytest.mark.parametrize("prompt,expected_tool,expected_args", TEST_CASES)
def test_llm_tool_selection(prompt, expected_tool, expected_args):
    agent = PurchasingAgent({}, "2026-11-23")
    model_name = os.getenv("LLM_MODEL") or agent.models[0]
    client = agent.client
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "Kullanıcının sorusunu yanıtlamak için yalnızca en uygun tek aracı çağır."},
            {"role": "user", "content": prompt}
        ],
        tools=ERP_TOOL_SCHEMAS,
        tool_choice="required",
        temperature=0.0
    )
    tool_call = response.choices[0].message.tool_calls[0]
    assert tool_call.function.name == expected_tool
    args = json.loads(tool_call.function.arguments)
    for k, v in expected_args.items():
        assert args.get(k) == v