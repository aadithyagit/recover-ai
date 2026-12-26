# Contributing to RecoverAI

1. Work on a feature branch with focused, small commits.
2. Never add real customer data, live Razorpay keys (`rzp_live_*`), or weaken guardrail/safety tests.
3. Run verification before opening a pull request:
   ```bash
   cd backend
   pytest tests/ --cov=. --cov-report=term-missing -v
   python ml/strategy_benchmark.py
   ```
4. Clearly label all financial and recovery metrics as simulated when using synthetic cohorts.
