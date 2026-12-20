# QuorumPrice

Deployed on GenLayer StudioNet using GenVM v0.4. The intended consumer is a builder auditing a past valuation. There is no live trading signal, settlement, custody or payout.

## Interface

Call record("1704067200", "audit1") for the hour starting 2024-01-01 00:00 UTC. Inputs are strings. Use a ten-digit Unix timestamp divisible by 3600. The hour must have ended at least one hour earlier. Use a unique lowercase alphanumeric nonce of 1 to 32 characters per caller. Read get_report("<lowercase sender>-audit1"). Unknown keys return {}. There is no canonical latest price. Two separate reports may differ if a venue revises history.

## Evidence policy

The fixed source order is Coinbase Exchange, Bitstamp, Bitfinex. The contract expects Coinbase seconds and close at index 4, Bitstamp timestamp strings and close, Bitfinex milliseconds and close at index 2. The URL fixes the product. Missing, malformed, duplicate matching rows or unsupported price precision leave the corresponding slot null. These adapters assume the documented-style schemas used in synthetic tests. All three endpoints returned historical candles locally. Validator network availability and SDK compatibility remain unverified.

The strict_eq call covers the full ordered vector including nulls. Divergent validator observations may prevent consensus even when two venues agree. A failed transaction has no price verdict. On an agreed vector, a sorted pair qualifies if (high-low)*200 <= low. FULL uses the median when all three fit. PAIR uses the only qualifying pair and rounds half cents down. AMBIGUOUS covers overlapping qualifying pairs with excessive total spread. DIVERGENT means no pair fits. INSUFFICIENT means fewer than two usable sources. Treat null as unavailable. Example cents [10000,10040,10080] produce AMBIGUOUS. [10000,10001,99999] produce PAIR at 10000. Two correlated or compromised venues can dominate.

## Prior work

ListingProof checks one Coinbase product identity, market status and five restriction flags. Shared techniques include HTTPS, strict equality, nonce keys and stored reports. This contract adds historical candle alignment, independent adapters and a spread rule. It cannot infer whether trading is enabled.

## Reproduce

Run python -B -m unittest -v test_quorum with Python 3.12. Tests use archived and synthetic HTTP, in-memory storage and a mock strict_eq. The abort test simulates an exception. No SDK, wallet or network required.

## StudioNet evidence

[Explorer](https://explorer-studio.genlayer.com/address/0x549D46Adc40DDC2ca5cd45b7611e3574b9943c34) | [Studio](https://studio.genlayer.com/?import-contract=0x549D46Adc40DDC2ca5cd45b7611e3574b9943c34)

All four transactions finalized with accepted outcomes and FINISHED_WITH_RETURN. Use get_report with each key below. Compare closes_cents and used against studio.json. FULL describes the three-venue spread check, not a count of validator votes.

- [deploy ](https://explorer-studio.genlayer.com/transactions/0x6a2d0ebfe5ab14883bfa4819a4709879575d134943e4a581ed93515e718e979d) 
- [record 1704067200 h1704067200](https://explorer-studio.genlayer.com/transactions/0xf5a1d021e231a0ef475a895fd0a296beeae04ec315b4e658314627907132681c) 0x935b50d3d7b47aaa7369d6e2ec6fbb220a90e5e5-h1704067200
- [record 1735689600 h1735689600](https://explorer-studio.genlayer.com/transactions/0xcce8b0222a686708e26bf5153e197d38bcf5ddc48a734a8eeed25c81e82dea94) 0x935b50d3d7b47aaa7369d6e2ec6fbb220a90e5e5-h1735689600
- [record 1767225600 h1767225600](https://explorer-studio.genlayer.com/transactions/0xf8108bd9c6cae663a0efa1b0a1c35421492c273fdbc1c6831105b62d93093fd3) 0x935b50d3d7b47aaa7369d6e2ec6fbb220a90e5e5-h1767225600

Run python -B check_evidence.py offline. With genlayer-py 0.19.0, python -B studio.py audit checks existing receipts and reads reports over the network. The run mode is for authorized testnet writes only. Keep original contract file bytes for SHA-256 verification.

## Local public API evidence

samples.json contains nine HTTP responses and three local reports. For January 1 at 00:00 UTC in 2024, 2025 and 2026 the medians in USD were 42470.00, 94211.00 and 87662.00. Run python -B capture.py new.json 1704067200 1735689600 1767225600 to repeat. Uses standard Python HTTP with the same Accept and User-Agent headers as the contract. Default Python headers encountered HTTP 403 at two venues. This is a local replay with a simulated sender and strict_eq. No wallet or blockchain is involved.

The parser checks exact timestamps, Bitstamp pair and low <= close <= high. The used list names the venues contributing to the price. The local median results all use three venues. Outlier tests use synthetic modifications.
