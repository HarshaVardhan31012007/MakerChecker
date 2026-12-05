"""Command-line entry points for validation and reviewed operations."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import sqlite3

from mcv.app.service import Agent, CONFIG, Unavailable, from_checkout, optional_module, preview_alias, preview_results


_COMMON = {"validate", "list-cases", "get-case", "verify", "export-csv"}
_REVIEW = {"list-proposals", "propose", "propose-inbox", "replay-proposal", "replay"}
_COMMANDS = {
    "maker": _COMMON | {"submit", "maker-analytics"},
    "checker": _COMMON | _REVIEW | {"decide", "checker-analytics", "suggest-alias", "propose-alias",
                                    "suggest-case-aliases", "propose-case-alias"},
    "admin": _COMMON | _REVIEW | {"import-baseline", "approve-proposal", "reject-proposal", "revert",
                                  "issue-agent-token", "revoke-agent-token"},
}


def write_result(result, output=None):
    body = json.dumps(result, ensure_ascii=True, indent=2) + "\n"
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(body, encoding="utf-8")
    else:
        print(body, end="")


def build_parser():
    parser = argparse.ArgumentParser(prog="mcv")
    parser.add_argument("--user", help="Sign in with a Core account. Password is prompted securely.")
    parser.add_argument("--agent", action="store_true", help="Read an agent token from MCV_AGENT_TOKEN")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate")
    validate.add_argument("--all", action="store_true", required=True)
    validate.add_argument("--preview", action="store_true", help="Run the existing synthetic prototype without saving decisions")
    validate.add_argument("--output", type=Path)
    for name in ("list-cases", "list-proposals", "propose-inbox", "revert", "export-csv",
                 "maker-analytics", "checker-analytics"):
        commands.add_parser(name)
    commands.add_parser("issue-agent-token").add_argument("--minutes", type=int, default=60)
    commands.add_parser("revoke-agent-token").add_argument("token_id")
    commands.add_parser("get-case").add_argument("request_id")
    commands.add_parser("verify").add_argument("--expected-head")
    commands.add_parser("replay").add_argument("run_id")
    submit = commands.add_parser("submit")
    submit.add_argument("request_id")
    submit.add_argument("submission_id")
    suggest = commands.add_parser("suggest-alias", help="Rank known fields for a new source label")
    suggest.add_argument("label")
    suggest.add_argument("--source")
    suggest.add_argument("--preview", action="store_true", help="Use the synthetic rules without writing a proposal")
    alias = commands.add_parser("propose-alias", help="Send a selected alias suggestion to Rule Replay")
    alias.add_argument("label")
    alias.add_argument("--source")
    alias.add_argument("--field", required=True)
    alias.add_argument("--base-hash", required=True)
    case_suggest = commands.add_parser("suggest-case-aliases", help="Rank aliases for the latest case's unmapped audit labels")
    case_suggest.add_argument("request_id")
    case_alias = commands.add_parser("propose-case-alias", help="Replay a selected mapping from a saved audit finding")
    case_alias.add_argument("request_id")
    case_alias.add_argument("label", help="Exact finding_label returned by suggest-case-aliases")
    case_alias.add_argument("--field", required=True)
    case_alias.add_argument("--run-id", required=True)
    case_alias.add_argument("--result-hash", required=True)
    decide = commands.add_parser("decide")
    decide.add_argument("request_id")
    decide.add_argument("run_id")
    decide.add_argument("result_hash")
    decide.add_argument("choice", choices=("Approve", "Investigate"))
    decide.add_argument("--note", default="")
    for action in ("import-baseline", "propose"):
        commands.add_parser(action).add_argument("file", nargs="?", type=Path, default=CONFIG / "ruleset.yaml")
    for action in ("replay-proposal", "approve-proposal", "reject-proposal"):
        command = commands.add_parser(action)
        command.add_argument("proposal_id")
        if action == "reject-proposal":
            command.add_argument("reason")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate" and args.preview:
            write_result(preview_results(), args.output)
            return
        if args.command == "suggest-alias" and args.preview:
            write_result(preview_alias(args.label, args.source))
            return
        if bool(args.user) == args.agent:
            raise ValueError("Use either --user or --agent for authenticated actions")
        if args.agent:
            actor = Agent(os.environ.get("MCV_AGENT_TOKEN", ""))
        else:
            accounts = optional_module("mcv.app.accounts")
            if accounts is None or not callable(getattr(accounts, "sign_in", None)):
                raise Unavailable("Core sign-in hand-off is pending")
            actor = accounts.sign_in(args.user, getpass("Password: "))
            desk = accounts.workspace_for(actor)
            if args.command not in _COMMANDS.get(desk, set()):
                raise PermissionError("This account cannot perform that workspace action")
        service = from_checkout()
        if args.command == "get-case" and not args.agent:
            write_result(service.get_case(actor, args.request_id, inspect=desk == "checker"))
            return
        if args.command == "validate":
            write_result(service.run_all(actor), args.output)
            return
        if args.command in {"propose", "import-baseline"}:
            suffix = args.file.suffix.lower()
            if suffix not in {".yaml", ".yml", ".json"}:
                raise ValueError("Provide a JSON or YAML ruleset")
            with args.file.open("rb") as source:
                text = source.read(1024 * 1024 + 1).decode("utf-8-sig")
            method = getattr(service, args.command.replace("-", "_"))
            write_result(method(actor, text, "json" if suffix == ".json" else "yaml"))
            return
        if args.command == "export-csv":
            print(service.export_csv(actor), end="")
            return
        arguments = {key: value for key, value in vars(args).items() if key not in {"user", "agent", "command", "preview"}}
        method = getattr(service, args.command.replace("-", "_"))
        write_result(method(actor, **arguments))
    except (Unavailable, OSError, ValueError, PermissionError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"mcv: {error}\n")
