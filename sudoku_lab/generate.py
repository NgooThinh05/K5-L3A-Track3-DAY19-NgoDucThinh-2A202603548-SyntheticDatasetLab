"""Rollout generator for Mini-Sudoku synthetic dataset (OpenRouter & Ollama)."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from .env import PuzzleSpec, generate_puzzle
from .verifier import verify_v1_naive, verify_v2

DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

PILOT_SPEC_OPENROUTER: list[tuple[int, str, int, int]] = [
    # (size, difficulty, start_seed, count)
    (6, "hard", 100, 2),
    (9, "easy", 200, 2),
    (9, "medium", 300, 2),
    (9, "hard", 400, 2),
]

PILOT_SPEC_OLLAMA: list[tuple[int, str, int, int]] = [
    (4, "easy", 100, 2),
    (4, "medium", 200, 2),
    (4, "hard", 300, 2),
    (6, "easy", 400, 2),
]

FULL_SPEC_DEFAULT: list[tuple[int, str, int, int]] = [
    (4, "easy", 1000, 10),
    (4, "medium", 1100, 10),
    (4, "hard", 1200, 5),
]

SYSTEM_PROMPT = (
    "You are solving a Sudoku logic puzzle. "
    "Follow all rules strictly and end your response with EXACTLY ONE `ANSWER:` line "
    "followed by the completed grid rows."
)


def _load_dotenv() -> None:
    """Load key=value pairs from workspace .env without overriding existing os.environ."""
    repo_root = Path(__file__).resolve().parent.parent
    env_path = repo_root / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def parse_spec_arg(spec_str: str) -> list[tuple[int, str, int, int]]:
    """Parse custom task spec like '6:hard:1000:10,9:easy:1100:15,9:medium:1200:15'."""
    items: list[tuple[int, str, int, int]] = []
    for part in spec_str.split(","):
        part = part.strip()
        if not part:
            continue
        size_s, diff, seed_s, count_s = part.split(":")
        items.append((int(size_s), diff.strip(), int(seed_s), int(count_s)))
    return items


def build_tasks(spec: list[tuple[int, str, int, int]]) -> list[PuzzleSpec]:
    tasks: list[PuzzleSpec] = []
    for size, diff, start_seed, count in spec:
        for offset in range(count):
            tasks.append(generate_puzzle(seed=start_seed + offset, size=size, difficulty=diff))
    return tasks


def check_ollama(host: str) -> list[str]:
    resp = requests.get(f"{host.rstrip('/')}/api/tags", timeout=5)
    resp.raise_for_status()
    data = resp.json()
    return [m.get("name", "") for m in data.get("models", [])]


def check_openrouter(api_key: str) -> str:
    if not api_key:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Add OPENROUTER_API_KEY=... to .env or environment."
        )
    resp = requests.get(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json().get("data", {})
    label = data.get("label") or "key_ok"
    return f"OpenRouter OK ({label}, limit_remaining={data.get('limit_remaining')})"


def _split_think_tags(content: str, thinking: str) -> tuple[str, str]:
    if not thinking and "<think>" in content:
        m = re.search(r"<think>(.*?)</think>(.*)", content, flags=re.DOTALL)
        if m:
            return m.group(2).strip(), m.group(1).strip()
        idx = content.find("<think>")
        return content[:idx].strip(), content[idx + len("<think>") :].strip()
    return content, thinking


def call_ollama_chat(
    host: str,
    model: str,
    prompt: str,
    temperature: float,
    top_p: float,
    num_predict: int,
    rollout_seed: int,
    timeout: int = 120,
) -> tuple[str, str, float, dict]:
    t0 = time.perf_counter()
    resp = requests.post(
        f"{host.rstrip('/')}/api/chat",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
                "num_predict": num_predict,
                "seed": rollout_seed,
            },
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    latency = time.perf_counter() - t0
    data = resp.json()
    msg = data.get("message", {})
    content = msg.get("content", "") or ""
    thinking = msg.get("thinking", "") or ""
    content, thinking = _split_think_tags(content, thinking)
    meta = {
        "provider": "ollama",
        "eval_count": data.get("eval_count"),
        "prompt_eval_count": data.get("prompt_eval_count"),
        "done_reason": data.get("done_reason"),
    }
    return content, thinking, latency, meta


def call_openrouter_chat(
    api_key: str,
    model: str,
    prompt: str,
    num_predict: int,
    rollout_seed: int,
    reasoning_effort: str = "low",
    send_sampling: bool = False,
    temperature: float = 0.7,
    top_p: float = 0.9,
    timeout: int = 120,
) -> tuple[str, str, float, dict]:
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": num_predict,
        "seed": rollout_seed,
    }
    if reasoning_effort:
        payload["reasoning"] = {"effort": reasoning_effort}
    if send_sampling:
        payload["temperature"] = temperature
        payload["top_p"] = top_p

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "LAB19-Sudoku-SyntheticDataset",
    }

    last_err: Exception | None = None
    for attempt in range(4):
        try:
            t0 = time.perf_counter()
            resp = requests.post(
                DEFAULT_OPENROUTER_URL,
                headers=headers,
                json=payload,
                timeout=timeout,
            )
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            if resp.status_code >= 400:
                raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:500]}")
            latency = time.perf_counter() - t0
            data = resp.json()
            choice = (data.get("choices") or [{}])[0]
            msg = choice.get("message", {})
            content = msg.get("content") or ""
            thinking = msg.get("reasoning") or msg.get("reasoning_content") or ""
            content, thinking = _split_think_tags(content, thinking)
            usage = data.get("usage", {})
            meta = {
                "provider": "openrouter",
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "total_tokens": usage.get("total_tokens"),
                "finish_reason": choice.get("finish_reason"),
                "reasoning_effort": reasoning_effort or None,
                "returned_model": data.get("model"),
            }
            return content, thinking, latency, meta
        except requests.RequestException as exc:
            last_err = exc
            if attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            raise
    raise RuntimeError(f"OpenRouter request failed after retries: {last_err}")


def load_completed_keys(path: Path) -> set[tuple[str, int]]:
    done: set[tuple[str, int]] = set()
    if not path.exists():
        return done
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                done.add((rec["task_id"], int(rec["rollout_idx"])))
            except (json.JSONDecodeError, KeyError, ValueError):
                continue
    return done


def main() -> int:
    _load_dotenv()

    parser = argparse.ArgumentParser(description="Generate Sudoku rollouts via OpenRouter or Ollama.")
    parser.add_argument("--provider", choices=["openrouter", "ollama"], default="ollama")
    parser.add_argument("--host", default=DEFAULT_OLLAMA_HOST, help="Ollama server URL")
    parser.add_argument("--check-provider", action="store_true", help="Check provider health/auth")
    parser.add_argument("--check-ollama", action="store_true", help="Alias for --check-provider (ollama)")
    parser.add_argument("--model", default="", help="Model ID (default: openai/gpt-6-luna or qwen2.5:3b)")
    parser.add_argument("--mode", choices=["pilot", "full"], default="pilot")
    parser.add_argument(
        "--spec",
        default="",
        help="Optional task spec override, e.g. '6:hard:1000:10,9:easy:1100:15,9:medium:1200:15'",
    )
    parser.add_argument("--k", type=int, default=0, help="Rollouts per task (default: 3 pilot, 4 full)")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-p", type=float, default=0.9)
    parser.add_argument("--send-sampling", action="store_true", help="Send temperature/top_p to OpenRouter")
    parser.add_argument(
        "--reasoning-effort",
        choices=["none", "low", "medium", "high", "xhigh", "max", ""],
        default="low",
        help="OpenRouter reasoning effort (default: low)",
    )
    parser.add_argument("--num-predict", type=int, default=0, help="Max tokens (default: 2048 OpenRouter, 768 Ollama)")
    parser.add_argument("--workers", type=int, default=0, help="Concurrent workers (default: 4 OpenRouter, 1 Ollama)")
    parser.add_argument("--out", default="", help="Output JSONL path")
    parser.add_argument("--resume", action="store_true", help="Skip already completed (task_id, rollout_idx)")
    args = parser.parse_args()

    provider = "ollama" if args.check_ollama else args.provider
    model = args.model or ("openai/gpt-6-luna" if provider == "openrouter" else "qwen2.5:3b")
    num_predict = args.num_predict if args.num_predict > 0 else (2048 if provider == "openrouter" else 768)
    workers = args.workers if args.workers > 0 else (4 if provider == "openrouter" else 1)

    if args.check_provider or args.check_ollama:
        if provider == "ollama":
            try:
                models = check_ollama(args.host)
            except Exception as exc:
                print(f"Ollama unreachable at {args.host}: {exc}")
                return 1
            print(f"Ollama OK at {args.host}. Models: {models}")
            return 0
        else:
            api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
            try:
                msg = check_openrouter(api_key)
            except Exception as exc:
                print(f"OpenRouter check failed: {exc}")
                return 1
            print(msg)
            return 0

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if provider == "openrouter":
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set in environment or .env.")
    else:
        models = check_ollama(args.host)
        if model not in models and f"{model}:latest" not in models:
            print(f"Warning: model {model!r} not in Ollama tags {models}; attempting anyway.")

    k = args.k if args.k > 0 else (3 if args.mode == "pilot" else 4)
    if args.spec:
        spec = parse_spec_arg(args.spec)
    elif args.mode == "pilot":
        spec = PILOT_SPEC_OPENROUTER if provider == "openrouter" else PILOT_SPEC_OLLAMA
    else:
        spec = FULL_SPEC_DEFAULT

    tasks = build_tasks(spec)
    default_name = "pilot_rollouts.jsonl" if args.mode == "pilot" else "raw_rollouts.jsonl"
    out_path = Path(args.out) if args.out else Path(__file__).resolve().parent / "data" / default_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    completed = load_completed_keys(out_path) if args.resume else set()
    if not args.resume and out_path.exists():
        out_path.unlink()

    jobs: list[tuple[PuzzleSpec, int]] = []
    for puzzle in tasks:
        for r_idx in range(k):
            if (puzzle.task_id, r_idx) not in completed:
                jobs.append((puzzle, r_idx))

    total_expected = len(tasks) * k
    done_count = total_expected - len(jobs)
    pass_count = 0
    lock = threading.Lock()

    print(
        f"Starting {args.mode} generation: {len(tasks)} tasks x {k} rollouts = {total_expected} "
        f"(pending={len(jobs)}) | provider={provider} | model={model} | workers={workers} "
        f"| effort={args.reasoning_effort if provider == 'openrouter' else 'n/a'} | out={out_path}",
        flush=True,
    )

    def _run_one(item: tuple[PuzzleSpec, int]) -> None:
        nonlocal done_count, pass_count
        puzzle, r_idx = item
        rollout_seed = puzzle.seed * 100 + r_idx
        if provider == "openrouter":
            raw_output, thinking, latency, meta = call_openrouter_chat(
                api_key=api_key,
                model=model,
                prompt=puzzle.prompt,
                num_predict=num_predict,
                rollout_seed=rollout_seed,
                reasoning_effort=args.reasoning_effort,
                send_sampling=args.send_sampling,
                temperature=args.temperature,
                top_p=args.top_p,
            )
        else:
            raw_output, thinking, latency, meta = call_ollama_chat(
                host=args.host,
                model=model,
                prompt=puzzle.prompt,
                temperature=args.temperature,
                top_p=args.top_p,
                num_predict=num_predict,
                rollout_seed=rollout_seed,
            )

        v1 = verify_v1_naive(raw_output, puzzle)
        v2 = verify_v2(raw_output, puzzle)

        record = {
            "task_id": puzzle.task_id,
            "seed": puzzle.seed,
            "size": puzzle.size,
            "box_rows": puzzle.box_rows,
            "box_cols": puzzle.box_cols,
            "difficulty": puzzle.difficulty,
            "num_blanks": puzzle.num_blanks,
            "given_grid": puzzle.given_grid,
            "reference_solution": puzzle.reference_solution,
            "system_prompt": SYSTEM_PROMPT,
            "prompt": puzzle.prompt,
            "provider": provider,
            "model": model,
            "temperature": args.temperature if (provider == "ollama" or args.send_sampling) else None,
            "top_p": args.top_p if (provider == "ollama" or args.send_sampling) else None,
            "reasoning_effort": args.reasoning_effort if provider == "openrouter" else None,
            "num_predict": num_predict,
            "rollout_idx": r_idx,
            "rollout_seed": rollout_seed,
            "thinking": thinking,
            "raw_output": raw_output,
            "latency_sec": round(latency, 3),
            "api_meta": meta,
            "v1_naive": v1.to_dict(),
            "v2": v2.to_dict(),
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }

        with lock:
            with out_path.open("a", encoding="utf-8") as fout:
                fout.write(json.dumps(record, ensure_ascii=False) + "\n")
                fout.flush()
            done_count += 1
            if v2.passed:
                pass_count += 1
            print(
                f"[{done_count}/{total_expected}] {puzzle.task_id} r{r_idx}: "
                f"v2={'PASS' if v2.passed else 'FAIL'} ({v2.reason_code}) "
                f"v1={'PASS' if v1.passed else 'FAIL'} {latency:.2f}s",
                flush=True,
            )

    if workers <= 1:
        for job in jobs:
            _run_one(job)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_run_one, job) for job in jobs]
            for fut in concurrent.futures.as_completed(futs):
                fut.result()

    print(f"Finished {done_count}/{total_expected} rollouts. Live v2 PASS count (this session): {pass_count}.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
