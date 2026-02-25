"""Phase 5: data fusion plus broker adapters and full paper-trading lifecycle simulation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
from typing import Any, Protocol


@dataclass(frozen=True)
class SignalPacket:
    """Single normalized signal from internal data or OSINT source."""

    source: str
    symbol: str
    direction: str
    confidence: float
    impact_score: float
    recency_minutes: int


@dataclass(frozen=True)
class FusedSignal:
    """Fused trading signal after weighted scoring."""

    symbol: str
    score: float
    side: str
    supporting_sources: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class TradePlan:
    """Execution-ready trade plan constrained to allowed brokers."""

    symbol: str
    side: str
    quantity: float
    venue: str
    max_slippage_bps: float
    thesis_score: float
    order_type: str = "MKT"
    time_in_force: str = "DAY"
    instrument_type: str = "STOCK"
    limit_price: float | None = None


@dataclass(frozen=True)
class ExecutionReceipt:
    """Immutable record returned by execution gateway."""

    order_id: str
    venue: str
    symbol: str
    status: str
    filled_quantity: float
    timestamp_utc: str
    mode: str
    broker_order_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class MarketQuote:
    """Best-effort quote used for paper simulation and slippage math."""

    symbol: str
    bid: float
    ask: float
    last: float
    timestamp_utc: str
    source: str

    @property
    def mid(self) -> float:
        return round((self.bid + self.ask) / 2.0, 6)

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["mid"] = self.mid
        return payload


@dataclass(frozen=True)
class FillEvent:
    """Paper fill detail for lifecycle audit."""

    quantity: float
    price: float
    slippage_bps: float
    timestamp_utc: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class OrderLifecycle:
    """State machine output for simulated or broker-backed order flow."""

    order_id: str
    states: list[str]
    fills: list[FillEvent]

    def to_dict(self) -> dict[str, object]:
        return {
            "order_id": self.order_id,
            "states": list(self.states),
            "fills": [fill.to_dict() for fill in self.fills],
        }


@dataclass(frozen=True)
class PositionSnapshot:
    """Current position and realized/unrealized PnL for the symbol."""

    symbol: str
    quantity: float
    avg_price: float
    market_price: float
    market_value: float
    unrealized_pnl: float
    realized_pnl: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class BrokerRuntimeStatus:
    """Broker runtime health and SDK availability snapshot."""

    venue: str
    sdk_available: bool
    using_simulation: bool
    paper_mode: bool
    sandbox_mode: bool
    detail: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class PaperLedger:
    """In-memory paper account ledger for deterministic tests and smoke runs."""

    cash_usd: float = 1_000_000.0
    realized_pnl: dict[str, float] = field(default_factory=dict)
    positions: dict[str, tuple[float, float]] = field(default_factory=dict)

    def apply_fill(self, symbol: str, side: str, quantity: float, price: float) -> PositionSnapshot:
        old_qty, old_avg = self.positions.get(symbol, (0.0, 0.0))
        realized = self.realized_pnl.get(symbol, 0.0)

        if side.upper() == "BUY":
            total_cost = (old_qty * old_avg) + (quantity * price)
            new_qty = old_qty + quantity
            new_avg = 0.0 if new_qty == 0 else total_cost / new_qty
            self.cash_usd -= quantity * price
        else:
            new_qty = old_qty - quantity
            new_avg = old_avg if new_qty != 0 else 0.0
            realized += quantity * (price - old_avg)
            self.cash_usd += quantity * price

        self.positions[symbol] = (new_qty, new_avg)
        self.realized_pnl[symbol] = realized

        market_value = new_qty * price
        unrealized = (price - new_avg) * new_qty
        return PositionSnapshot(
            symbol=symbol,
            quantity=round(new_qty, 6),
            avg_price=round(new_avg, 6),
            market_price=round(price, 6),
            market_value=round(market_value, 2),
            unrealized_pnl=round(unrealized, 2),
            realized_pnl=round(realized, 2),
        )


class PaperLedgerStore:
    """SQLite persistence for paper lifecycle events and positions."""

    def __init__(self, db_path: Path, encryption_key: str | None = None) -> None:
        self.db_path = db_path
        self.encryption_key = encryption_key or os.getenv("LEGIONFORGE_PAPER_DB_KEY")
        self.backend = "sqlite3"
        self.encryption_active = False
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if self.encryption_key:
            try:
                from pysqlcipher3 import dbapi2 as sqlcipher

                connection = sqlcipher.connect(str(self.db_path))
                escaped_key = self.encryption_key.replace("'", "''")
                connection.execute(f"PRAGMA key = '{escaped_key}'")
                connection.execute("PRAGMA cipher_compatibility = 4")
                connection.execute("PRAGMA kdf_iter = 256000")
                connection.execute("PRAGMA journal_mode=WAL")
                self.backend = "sqlcipher"
                self.encryption_active = True
                return connection
            except Exception:
                self.backend = "sqlite3"
                self.encryption_active = False
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_fills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    slippage_bps REAL NOT NULL,
                    timestamp_utc TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_positions (
                    symbol TEXT PRIMARY KEY,
                    quantity REAL NOT NULL,
                    avg_price REAL NOT NULL,
                    market_price REAL NOT NULL,
                    market_value REAL NOT NULL,
                    unrealized_pnl REAL NOT NULL,
                    realized_pnl REAL NOT NULL,
                    updated_utc TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def store_status(self) -> dict[str, object]:
        return {
            "db_path": str(self.db_path),
            "exists": self.db_path.exists(),
            "backend": self.backend,
            "encryption_active": self.encryption_active,
        }

    def record_fill_and_position(self, order_id: str, symbol: str, side: str, fill: FillEvent, position: PositionSnapshot) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO paper_fills (order_id, symbol, side, quantity, price, slippage_bps, timestamp_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    symbol,
                    side.upper(),
                    float(fill.quantity),
                    float(fill.price),
                    float(fill.slippage_bps),
                    fill.timestamp_utc,
                ),
            )
            conn.execute(
                """
                INSERT INTO paper_positions (
                    symbol, quantity, avg_price, market_price, market_value, unrealized_pnl, realized_pnl, updated_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    quantity = excluded.quantity,
                    avg_price = excluded.avg_price,
                    market_price = excluded.market_price,
                    market_value = excluded.market_value,
                    unrealized_pnl = excluded.unrealized_pnl,
                    realized_pnl = excluded.realized_pnl,
                    updated_utc = excluded.updated_utc
                """,
                (
                    position.symbol,
                    float(position.quantity),
                    float(position.avg_price),
                    float(position.market_price),
                    float(position.market_value),
                    float(position.unrealized_pnl),
                    float(position.realized_pnl),
                    fill.timestamp_utc,
                ),
            )
            conn.commit()

    def latest_position(self, symbol: str) -> PositionSnapshot | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT symbol, quantity, avg_price, market_price, market_value, unrealized_pnl, realized_pnl
                FROM paper_positions
                WHERE symbol = ?
                """,
                (symbol,),
            ).fetchone()
        if row is None:
            return None
        return PositionSnapshot(
            symbol=str(row[0]),
            quantity=float(row[1]),
            avg_price=float(row[2]),
            market_price=float(row[3]),
            market_value=float(row[4]),
            unrealized_pnl=float(row[5]),
            realized_pnl=float(row[6]),
        )


class BrokerAdapter(Protocol):
    """Minimal adapter protocol implemented by each broker connector."""

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        ...

    def get_quote(self, symbol: str) -> MarketQuote:
        ...


class IBKRAdapter:
    """IBKR execution adapter with optional ib_insync integration."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 7497,
        client_id: int = 2201,
        paper_account: bool = True,
        client: Any | None = None,
        allow_simulated_fallback: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.client_id = client_id
        self.paper_account = paper_account
        self.client = client
        self.allow_simulated_fallback = allow_simulated_fallback

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def _simulated_receipt(self, plan: TradePlan, mode: str, reason: str) -> ExecutionReceipt:
        timestamp = self._utc_now()
        material = f"ibkr|{plan.symbol}|{plan.side}|{plan.quantity:.8f}|{mode}|{reason}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue="ibkr",
            symbol=plan.symbol,
            status="simulated",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=f"sim-{order_id}",
        )

    def _simulated_quote(self, symbol: str, reason: str) -> MarketQuote:
        basis = int(sha256(f"{symbol}:{reason}".encode("utf-8")).hexdigest()[:6], 16)
        last = 40.0 + ((basis % 10000) / 100.0)
        spread = max(0.01, round(last * 0.0005, 4))
        return MarketQuote(
            symbol=symbol,
            bid=round(last - spread, 4),
            ask=round(last + spread, 4),
            last=round(last, 4),
            timestamp_utc=self._utc_now(),
            source=f"simulated-ibkr:{reason}",
        )

    def _build_contract(self, plan: TradePlan) -> Any:
        from ib_insync import Future, Option, Stock

        instrument = plan.instrument_type.upper()
        if instrument == "STOCK":
            return Stock(plan.symbol, "SMART", "USD")
        if instrument == "OPTION":
            parts = plan.symbol.split(":")
            if len(parts) != 5:
                raise ValueError("option symbol must be SYMBOL:YYYYMMDD:STRIKE:RIGHT:EXCHANGE")
            symbol, expiry, strike, right, exchange = parts
            return Option(symbol, expiry, float(strike), right.upper(), exchange)
        if instrument == "FUTURE":
            parts = plan.symbol.split(":")
            if len(parts) != 3:
                raise ValueError("future symbol must be SYMBOL:YYYYMM:EXCHANGE")
            symbol, expiry, exchange = parts
            return Future(symbol, expiry, exchange)
        raise ValueError(f"unsupported IBKR instrument_type={plan.instrument_type}")

    def get_quote(self, symbol: str) -> MarketQuote:
        if self.client is not None and hasattr(self.client, "get_quote"):
            payload = self.client.get_quote(symbol)
            return MarketQuote(
                symbol=symbol,
                bid=float(payload["bid"]),
                ask=float(payload["ask"]),
                last=float(payload["last"]),
                timestamp_utc=str(payload.get("timestamp_utc") or self._utc_now()),
                source=str(payload.get("source") or "client-ibkr"),
            )

        try:
            from ib_insync import IB, Stock
        except Exception as exc:  # pragma: no cover
            return self._simulated_quote(symbol, reason=f"ib_insync-unavailable:{exc.__class__.__name__}")

        ib = IB()
        try:
            ib.connect(self.host, self.port, clientId=self.client_id, readonly=True, timeout=6.0)
            contract = Stock(symbol, "SMART", "USD")
            ticker = ib.reqMktData(contract, "", False, False)
            ib.sleep(0.5)
            bid = float(ticker.bid or ticker.last or 0.0)
            ask = float(ticker.ask or ticker.last or bid)
            last = float(ticker.last or (bid + ask) / 2.0)
            if bid <= 0 or ask <= 0 or last <= 0:
                return self._simulated_quote(symbol, reason="empty-market-data")
            return MarketQuote(
                symbol=symbol,
                bid=bid,
                ask=ask,
                last=last,
                timestamp_utc=self._utc_now(),
                source="ibkr-market-data",
            )
        except Exception as exc:  # pragma: no cover
            return self._simulated_quote(symbol, reason=f"ibkr-market-data-error:{exc.__class__.__name__}")
        finally:
            if ib.isConnected():
                ib.disconnect()

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        if self.client is not None:
            broker_order_id = str(self.client.place_order(plan.symbol, plan.side, plan.quantity, mode=mode))
            timestamp = self._utc_now()
            return ExecutionReceipt(
                order_id=sha256(f"ibkr|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="ibkr",
                symbol=plan.symbol,
                status="accepted",
                filled_quantity=plan.quantity,
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )

        try:
            from ib_insync import IB, LimitOrder, MarketOrder
        except Exception as exc:  # pragma: no cover - covered by fallback path tests.
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason=f"ib_insync-unavailable:{exc.__class__.__name__}")
            raise RuntimeError("ib_insync not available for IBKR order execution") from exc

        ib = IB()
        try:
            ib.connect(self.host, self.port, clientId=self.client_id, readonly=False, timeout=6.0)
            contract = self._build_contract(plan)
            if plan.order_type.upper() == "LMT" and plan.limit_price is not None:
                order = LimitOrder(plan.side.upper(), float(plan.quantity), float(plan.limit_price), tif=plan.time_in_force)
            else:
                order = MarketOrder(plan.side.upper(), float(plan.quantity), tif=plan.time_in_force)
            trade = ib.placeOrder(contract, order)
            ib.sleep(0.5)
            broker_order_id = str(trade.order.permId or trade.order.orderId)
            status = trade.orderStatus.status.lower() if trade.orderStatus and trade.orderStatus.status else "submitted"
            timestamp = self._utc_now()
            return ExecutionReceipt(
                order_id=sha256(f"ibkr|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="ibkr",
                symbol=plan.symbol,
                status=status,
                filled_quantity=float(trade.orderStatus.filled or 0.0),
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )
        finally:
            if ib.isConnected():
                ib.disconnect()


class CoinbaseAdvancedAdapter:
    """Coinbase Advanced Trade adapter using the official SDK if available."""

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        sandbox: bool = True,
        client: Any | None = None,
        allow_simulated_fallback: bool = True,
    ) -> None:
        self.api_key = api_key or os.getenv("COINBASE_API_KEY")
        self.api_secret = api_secret or os.getenv("COINBASE_API_SECRET")
        self.sandbox = sandbox
        self.client = client
        self.allow_simulated_fallback = allow_simulated_fallback

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def _simulated_receipt(self, plan: TradePlan, mode: str, reason: str) -> ExecutionReceipt:
        timestamp = self._utc_now()
        material = f"coinbase|{plan.symbol}|{plan.side}|{plan.quantity:.8f}|{mode}|{reason}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue="coinbase",
            symbol=plan.symbol,
            status="simulated",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=f"sim-{order_id}",
        )

    def _simulated_quote(self, symbol: str, reason: str) -> MarketQuote:
        basis = int(sha256(f"{symbol}:{reason}".encode("utf-8")).hexdigest()[:6], 16)
        last = 900.0 + ((basis % 100000) / 100.0)
        spread = max(0.01, round(last * 0.001, 4))
        return MarketQuote(
            symbol=symbol,
            bid=round(last - spread, 4),
            ask=round(last + spread, 4),
            last=round(last, 4),
            timestamp_utc=self._utc_now(),
            source=f"simulated-coinbase:{reason}",
        )

    def _product_id(self, symbol: str) -> str:
        if "-" in symbol:
            return symbol
        if symbol.endswith("USD"):
            return f"{symbol[:-3]}-USD"
        return f"{symbol}-USD"

    def _client(self) -> Any | None:
        if self.client is not None:
            return self.client
        try:
            from coinbase.rest import RESTClient
        except Exception:
            return None
        if not self.api_key or not self.api_secret:
            return None

        kwargs = {"api_key": self.api_key, "api_secret": self.api_secret}
        if self.sandbox:
            kwargs["base_url"] = "https://api-public.sandbox.exchange.coinbase.com"
        try:
            return RESTClient(**kwargs)
        except TypeError:
            return RESTClient(api_key=self.api_key, api_secret=self.api_secret)

    def get_quote(self, symbol: str) -> MarketQuote:
        client = self._client()
        if client is None:
            return self._simulated_quote(symbol, reason="coinbase-client-unavailable")

        product_id = self._product_id(symbol)
        try:
            product = client.get_product(product_id)
            payload = product.to_dict() if hasattr(product, "to_dict") else dict(product)
            bid = float(payload.get("bid") or payload.get("best_bid") or payload.get("price") or 0.0)
            ask = float(payload.get("ask") or payload.get("best_ask") or payload.get("price") or bid)
            last = float(payload.get("price") or ((bid + ask) / 2.0))
            if bid <= 0 or ask <= 0 or last <= 0:
                return self._simulated_quote(symbol, reason="coinbase-empty-product")
            return MarketQuote(
                symbol=symbol,
                bid=bid,
                ask=ask,
                last=last,
                timestamp_utc=self._utc_now(),
                source="coinbase-product",
            )
        except Exception as exc:  # pragma: no cover
            return self._simulated_quote(symbol, reason=f"coinbase-quote-error:{exc.__class__.__name__}")

    def place_order(self, plan: TradePlan, mode: str) -> ExecutionReceipt:
        if self.client is not None and hasattr(self.client, "place_order"):
            broker_order_id = str(self.client.place_order(plan.symbol, plan.side, plan.quantity, mode=mode))
            timestamp = self._utc_now()
            return ExecutionReceipt(
                order_id=sha256(f"coinbase|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="coinbase",
                symbol=plan.symbol,
                status="accepted",
                filled_quantity=plan.quantity,
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )

        client = self._client()
        if client is None:
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason="coinbase-client-unavailable")
            raise RuntimeError("Coinbase SDK not available for order execution")

        product_id = self._product_id(plan.symbol)
        client_order_id = sha256(f"{product_id}:{plan.side}:{plan.quantity}".encode("utf-8")).hexdigest()[:16]
        try:
            if plan.side.upper() == "BUY":
                response = client.market_order_buy(
                    client_order_id=client_order_id,
                    product_id=product_id,
                    quote_size=str(plan.quantity),
                )
            else:
                response = client.market_order_sell(
                    client_order_id=client_order_id,
                    product_id=product_id,
                    base_size=str(plan.quantity),
                )
            payload = response.to_dict() if hasattr(response, "to_dict") else dict(response)
            broker_order_id = str(payload.get("order_id") or payload.get("success_response", {}).get("order_id") or "unknown")
            timestamp = self._utc_now()
            return ExecutionReceipt(
                order_id=sha256(f"coinbase|{broker_order_id}|{timestamp}".encode("utf-8")).hexdigest()[:16],
                venue="coinbase",
                symbol=plan.symbol,
                status="accepted",
                filled_quantity=plan.quantity,
                timestamp_utc=timestamp,
                mode=mode,
                broker_order_id=broker_order_id,
            )
        except Exception as exc:  # pragma: no cover
            if self.allow_simulated_fallback:
                return self._simulated_receipt(plan, mode, reason=f"coinbase-order-error:{exc.__class__.__name__}")
            raise


class SignalFusion:
    """Fuse multiple signals with deterministic recency weighting."""

    def fuse(self, packets: list[SignalPacket]) -> FusedSignal:
        if not packets:
            raise ValueError("at least one signal packet is required")
        symbol = packets[0].symbol
        weighted_score = 0.0
        total_weight = 0.0
        sources: list[str] = []
        for packet in packets:
            if packet.symbol != symbol:
                raise ValueError("all signal packets must target same symbol")
            age_penalty = 1.0 / (1 + max(0, packet.recency_minutes))
            weight = packet.confidence * age_penalty
            directional = packet.impact_score if packet.direction.upper() == "BUY" else -packet.impact_score
            weighted_score += directional * weight
            total_weight += weight
            sources.append(packet.source)

        normalized = 0.0 if total_weight == 0 else weighted_score / total_weight
        side = "BUY" if normalized >= 0 else "SELL"
        return FusedSignal(
            symbol=symbol,
            score=round(abs(normalized), 4),
            side=side,
            supporting_sources=sources,
        )


class PaperExecutionEngine:
    """Paper execution lifecycle engine with slippage and position tracking."""

    def __init__(self, ledger: PaperLedger | None = None, store: PaperLedgerStore | None = None) -> None:
        self.ledger = ledger or PaperLedger()
        self.store = store

    @staticmethod
    def _slippage_bps(plan: TradePlan, quote: MarketQuote) -> float:
        spread_bps = 0.0 if quote.mid == 0 else ((quote.ask - quote.bid) / quote.mid) * 10_000
        thesis_adjustment = max(0.0, (1.0 - min(1.0, plan.thesis_score)) * 4.0)
        return round(min(plan.max_slippage_bps, spread_bps + thesis_adjustment), 4)

    @staticmethod
    def _fill_price(plan: TradePlan, quote: MarketQuote, slippage_bps: float) -> float:
        base = quote.ask if plan.side.upper() == "BUY" else quote.bid
        slip_factor = slippage_bps / 10_000.0
        if plan.side.upper() == "BUY":
            return round(base * (1.0 + slip_factor), 6)
        return round(base * (1.0 - slip_factor), 6)

    def execute(self, plan: TradePlan, quote: MarketQuote, mode: str) -> tuple[ExecutionReceipt, OrderLifecycle, PositionSnapshot]:
        timestamp = datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        material = f"paper|{plan.symbol}|{plan.side}|{plan.quantity:.6f}|{mode}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]

        slippage = self._slippage_bps(plan, quote)
        fill_price = self._fill_price(plan, quote, slippage)
        fill = FillEvent(
            quantity=plan.quantity,
            price=fill_price,
            slippage_bps=slippage,
            timestamp_utc=timestamp,
        )
        position = self.ledger.apply_fill(plan.symbol, plan.side, plan.quantity, fill_price)

        lifecycle = OrderLifecycle(
            order_id=order_id,
            states=["VALIDATED", "QUEUED", "ACKNOWLEDGED", "FILLED", "SETTLED"],
            fills=[fill],
        )
        if self.store is not None:
            self.store.record_fill_and_position(order_id, plan.symbol, plan.side, fill, position)
        receipt = ExecutionReceipt(
            order_id=order_id,
            venue=plan.venue.lower(),
            symbol=plan.symbol,
            status="filled",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=mode,
            broker_order_id=f"paper-{order_id}",
        )
        return receipt, lifecycle, position


class BrokerExecutionGateway:
    """Execution gateway that enforces venue policy and decision-trace discipline."""

    ALLOWED_BROKERS = {"ibkr", "coinbase"}
    ALLOWED_MODES = {"dry-run", "paper", "live"}

    def __init__(
        self,
        mode: str = "dry-run",
        ibkr_adapter: BrokerAdapter | None = None,
        coinbase_adapter: BrokerAdapter | None = None,
        ibkr_paper_port: int = 7497,
        coinbase_sandbox: bool = True,
        require_vault_evidence: bool = True,
        simulate_paper_lifecycle: bool = False,
        paper_engine: PaperExecutionEngine | None = None,
        paper_store: PaperLedgerStore | None = None,
    ) -> None:
        normalized_mode = mode.lower()
        if normalized_mode not in self.ALLOWED_MODES:
            raise ValueError(f"unsupported execution mode: {mode}")
        self.mode = normalized_mode
        self.require_vault_evidence = require_vault_evidence
        self.simulate_paper_lifecycle = simulate_paper_lifecycle
        self.paper_engine = paper_engine or PaperExecutionEngine(store=paper_store)
        self.last_lifecycle: OrderLifecycle | None = None
        self.last_position: PositionSnapshot | None = None
        self.last_quote: MarketQuote | None = None

        self.adapters: dict[str, BrokerAdapter] = {
            "ibkr": ibkr_adapter
            or IBKRAdapter(
                host=os.getenv("IBKR_HOST", "127.0.0.1"),
                port=ibkr_paper_port,
                client_id=int(os.getenv("IBKR_CLIENT_ID", "2201")),
                paper_account=(normalized_mode == "paper"),
            ),
            "coinbase": coinbase_adapter or CoinbaseAdvancedAdapter(sandbox=coinbase_sandbox),
        }

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def dry_run_validate(self, plan: TradePlan) -> dict[str, object]:
        """Run deterministic validation checks without placing orders."""
        checks = {
            "valid_quantity": plan.quantity > 0,
            "allowlisted_venue": plan.venue.lower() in self.ALLOWED_BROKERS,
            "valid_side": plan.side.upper() in {"BUY", "SELL"},
            "max_slippage_positive": plan.max_slippage_bps > 0,
            "thesis_nonzero": plan.thesis_score > 0,
        }
        return {
            "passed": all(checks.values()),
            "checks": checks,
            "plan": asdict(plan),
            "timestamp_utc": self._utc_now(),
        }

    @staticmethod
    def _sdk_available_ibkr() -> bool:
        try:
            import ib_insync  # noqa: F401
            return True
        except Exception:
            return False

    @staticmethod
    def _sdk_available_coinbase() -> bool:
        try:
            from coinbase.rest import RESTClient  # noqa: F401
            return True
        except Exception:
            return False

    def runtime_status(self) -> dict[str, BrokerRuntimeStatus]:
        """Return per-broker runtime readiness used by hardening and smoke reports."""
        ibkr_adapter = self.adapters["ibkr"]
        coinbase_adapter = self.adapters["coinbase"]
        ibkr_sdk = self._sdk_available_ibkr()
        coinbase_sdk = self._sdk_available_coinbase()
        return {
            "ibkr": BrokerRuntimeStatus(
                venue="ibkr",
                sdk_available=ibkr_sdk,
                using_simulation=(not ibkr_sdk) and getattr(ibkr_adapter, "allow_simulated_fallback", True),
                paper_mode=self.mode == "paper",
                sandbox_mode=False,
                detail=f"port={getattr(ibkr_adapter, 'port', 'n/a')}",
            ),
            "coinbase": BrokerRuntimeStatus(
                venue="coinbase",
                sdk_available=coinbase_sdk,
                using_simulation=(not coinbase_sdk) and getattr(coinbase_adapter, "allow_simulated_fallback", True),
                paper_mode=self.mode == "paper",
                sandbox_mode=bool(getattr(coinbase_adapter, "sandbox", False)),
                detail=f"sandbox={getattr(coinbase_adapter, 'sandbox', False)}",
            ),
        }

    def _dry_run_receipt(self, plan: TradePlan) -> ExecutionReceipt:
        timestamp = self._utc_now()
        material = f"{plan.symbol}|{plan.side}|{plan.quantity:.6f}|{plan.venue}|{self.mode}|{timestamp}"
        order_id = sha256(material.encode("utf-8")).hexdigest()[:16]
        return ExecutionReceipt(
            order_id=order_id,
            venue=plan.venue.lower(),
            symbol=plan.symbol,
            status="accepted",
            filled_quantity=plan.quantity,
            timestamp_utc=timestamp,
            mode=self.mode,
            broker_order_id=f"dry-{order_id}",
        )

    def _validate_decision_trace(self, decision_dataview_query: str | None) -> None:
        if self.require_vault_evidence and not (decision_dataview_query or "").strip():
            raise ValueError("vault dataview query text is required before submitting execution")

    def _validate_preconditions(
        self,
        plan: TradePlan,
        decision_id: str | None,
        decision_evidence: list[str] | None,
        decision_dataview_query: str | None,
    ) -> str:
        venue = plan.venue.lower()
        if venue not in self.ALLOWED_BROKERS:
            raise ValueError(f"unsupported broker venue: {plan.venue}")
        if plan.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.require_vault_evidence:
            if not decision_id or not decision_evidence:
                raise ValueError("vault evidence is required before submitting execution")
            self._validate_decision_trace(decision_dataview_query)
        return venue

    def submit_with_lifecycle(
        self,
        plan: TradePlan,
        decision_id: str | None = None,
        decision_evidence: list[str] | None = None,
        decision_dataview_query: str | None = None,
    ) -> tuple[ExecutionReceipt, OrderLifecycle | None, PositionSnapshot | None, MarketQuote | None]:
        venue = self._validate_preconditions(
            plan,
            decision_id,
            decision_evidence,
            decision_dataview_query,
        )

        if self.mode == "dry-run":
            return self._dry_run_receipt(plan), None, None, None

        adapter = self.adapters[venue]
        if self.mode == "paper" and self.simulate_paper_lifecycle:
            quote = adapter.get_quote(plan.symbol)
            receipt, lifecycle, position = self.paper_engine.execute(plan, quote=quote, mode=self.mode)
            self.last_lifecycle = lifecycle
            self.last_position = position
            self.last_quote = quote
            return receipt, lifecycle, position, quote

        receipt = adapter.place_order(plan, mode=self.mode)
        self.last_lifecycle = None
        self.last_position = None
        self.last_quote = None
        return receipt, None, None, None

    def submit(
        self,
        plan: TradePlan,
        decision_id: str | None = None,
        decision_evidence: list[str] | None = None,
        decision_dataview_query: str | None = None,
    ) -> ExecutionReceipt:
        receipt, _, _, _ = self.submit_with_lifecycle(
            plan,
            decision_id=decision_id,
            decision_evidence=decision_evidence,
            decision_dataview_query=decision_dataview_query,
        )
        return receipt


class ExecutionEngine:
    """Build and route trade plans from fused signals."""

    def build_plan(self, signal: FusedSignal) -> TradePlan:
        if signal.score < 0.15:
            raise ValueError("signal score below actionable threshold")
        venue = "coinbase" if "-" in signal.symbol or signal.symbol.endswith("USD") else "ibkr"
        quantity = max(1.0, round(signal.score * 10, 2))
        instrument = "CRYPTO" if venue == "coinbase" else "STOCK"
        return TradePlan(
            symbol=signal.symbol,
            side=signal.side,
            quantity=quantity,
            venue=venue,
            max_slippage_bps=12.0,
            thesis_score=signal.score,
            instrument_type=instrument,
        )
