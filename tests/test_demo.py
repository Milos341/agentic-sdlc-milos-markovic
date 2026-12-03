"""Tests for the runnable kata demo (VALUATION-STORY-001-S3)."""

import json
import runpy
import sys


def test_valuation_story_001_s3_kata_demo_prints_the_wallet_value(capsys):
    # GIVEN the demo wires the real handlers, use cases, an in-memory
    # repository and HttpRateProvider with a built-in fake http_get
    # supplying bitcoin 100 and petroleum 2 USD
    from wallet.demo import run

    # WHEN the demo runs
    printed_text = run()

    # THEN it adds 2 bitcoin and 3 petroleum through AddStockApiHandler
    # AND it prints the valuation response with total 206 and currency USD
    assert json.loads(printed_text) == {"total": 206, "currency": "USD"}
    # AND running the module as the main program prints the same text
    sys.modules.pop("wallet.demo", None)
    runpy.run_module("wallet.demo", run_name="__main__")
    assert capsys.readouterr().out.strip() == printed_text
