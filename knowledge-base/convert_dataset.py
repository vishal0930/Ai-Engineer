import json
import uuid
from pathlib import Path

inp = Path("train.jsonl")
out = Path("data/raw/raw_records.jsonl")

out.parent.mkdir(parents=True, exist_ok=True)

cnt = 0

with inp.open("r", encoding="utf-8") as f, out.open("w", encoding="utf-8") as w:
    for line in f:
        line = line.strip()
        if not line:
            continue

        x = json.loads(line)

        q = x.get("input", "").strip()
        a = x.get("output", "").strip()

        if not q or not a:
            continue

        rec = {
            "id": str(uuid.uuid4()),
            "title": q,
            "content": f"Question: {q}\n\nAnswer: {a}",
            "source": "insuranceQA-v2",
            "url": "",
            "language": "en",
            "metadata": {
                "category": "insurance",
                "dataset": "insuranceQA-v2"
            }
        }

        json.dump(rec, w, ensure_ascii=False)
        w.write("\n")
        cnt += 1

print(f"Converted {cnt} records.")