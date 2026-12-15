import React from "react";

// Operators that compare the close with the high or low of the last N candles.
const WINDOW_OPERATORS = new Set(["drops_from_high", "rises_from_low"]);
const DEFAULT_LOOKBACK = 20;

// Saved rules may still carry the old "buy"/"sell" labels; the values stay
// buy/sell for the engine, but they read as a long entry and an exit.
function ruleTokenLabel(token) {
    if (token?.type === "action" && token.value === "buy") return "long";
    if (token?.type === "action" && token.value === "sell") return "exit";
    return token?.label ?? token?.value ?? "";
}

export default function RuleBasedParameters({
    values,
    onChange
}) {
    const tokens = values.tokens || [];

    const availableChips = [
        {
            label: "IF",
            type: "keyword",
            value: "IF"
        },

        {
            label: "THEN",
            type: "keyword",
            value: "THEN"
        },

        {
            label: "AND",
            type: "keyword",
            value: "AND"
        },

        {
            label: "OR",
            type: "keyword",
            value: "OR"
        },

        {
            label: "price",
            type: "variable",
            value: "price"
        },

        {
            label: "moves up",
            type: "operator",
            value: "moves_up"
        },

        {
            label: "moves down",
            type: "operator",
            value: "moves_down"
        },

        {
            label: "drops from high",
            type: "operator",
            value: "drops_from_high"
        },

        {
            label: "rises from low",
            type: "operator",
            value: "rises_from_low"
        },

        {
            label: "above",
            type: "operator",
            value: "above"
        },

        {
            label: "below",
            type: "operator",
            value: "below"
        },

        {
            label: "long",
            type: "action",
            value: "buy"
        },

        {
            label: "exit",
            type: "action",
            value: "sell"
        }
    ];

    function getDefaultParamValue(chip) {
        if (chip.type === "operator") {
            return 1.0;
        }

        return undefined;
    }

    function hasLookback(token) {
        return WINDOW_OPERATORS.has(token?.value);
    }

    function handleAddToken(chip) {

        const newToken = {
            id: `${Date.now()}-${Math.random()}`,
            type: chip.type,
            label: chip.label,
            value: chip.value,
            paramValue: getDefaultParamValue(chip),
            ...(hasLookback(chip)
                ? { paramLookback: DEFAULT_LOOKBACK }
                : {})
        };

        onChange(
            "tokens",
            [
                ...tokens,
                newToken
            ]
        );
    }

    function handleRemoveToken(id) {

        onChange(
            "tokens",
            tokens.filter(
                (token) => token.id !== id
            )
        );
    }

    function handleUpdateParam(
        id,
        value,
        field = "paramValue"
    ) {

        const updated = tokens.map(
            (token) => {

                if (token.id !== id) {
                    return token;
                }

                return {
                    ...token,
                    [field]: value
                };
            }
        );

        onChange(
            "tokens",
            updated
        );
    }

    function shouldShowInput(token) {

        return (
            token.type === "operator"
        );
    }

    function getInputSuffix(token) {

        if (
            token.value === "above" ||
            token.value === "below"
        ) {
            return "";
        }

        return "%";
    }

    function getInputMin(token) {

        if (token.type === "action") {
            return 1;
        }

        return 0;
    }

    function getInputMax(token) {

        if (token.type === "action") {
            return 100;
        }

        return 100;
    }

    return (
        <div className="rule-builder-wrapper">

            <div className="rule-palette-box">

                <span className="sf-label rule-palette-title">
                    Click words to build your custom statement:
                </span>

                <div className="rule-palette-chips">

                    {availableChips.map(
                        (chip, index) => (

                            <button
                                key={`${chip.type}-${chip.value}-${index}`}
                                type="button"
                                className="sf-button sf-button--secondary sf-button--small"
                                onClick={() =>
                                    handleAddToken(chip)
                                }
                            >
                                + {chip.label}
                            </button>

                        )
                    )}

                </div>

            </div>

            <div className="rule-session-box">

                {tokens.length === 0 ? (

                    <div className="rule-empty-state">
                        Statement is empty. Click words from
                        the palette above to construct your
                        custom rules.
                    </div>

                ) : (

                    <div className="rule-statement-row active-statement-flow">

                        {tokens.map(
                            (token) => (

                                <div
                                    key={token.id}
                                    className="rule-token-pill"
                                >

                                    <span className="rule-token-label">
                                        {ruleTokenLabel(token)}
                                    </span>

                                    {shouldShowInput(token) && (

                                        <div className="rule-input-wrapper-inline">

                                            <input
                                                type="number"
                                                step="0.1"
                                                min={getInputMin(token)}
                                                max={getInputMax(token)}
                                                className="rule-pill-input"
                                                value={
                                                    token.paramValue ?? 1.0
                                                }
                                                onChange={(event) => {

                                                    const raw =
                                                        event.target.value;

                                                    if (raw === "") {

                                                        handleUpdateParam(
                                                            token.id,
                                                            ""
                                                        );

                                                        return;
                                                    }

                                                    handleUpdateParam(
                                                        token.id,
                                                        Number(raw)
                                                    );
                                                }}
                                            />

                                            {getInputSuffix(token) && (

                                                <span className="rule-input-suffix">
                                                    {getInputSuffix(token)}
                                                </span>

                                            )}

                                        </div>

                                    )}

                                    {hasLookback(token) && (

                                        <div className="rule-input-wrapper-inline">

                                            <span className="rule-input-suffix">
                                                over last
                                            </span>

                                            <input
                                                type="number"
                                                step="1"
                                                min={2}
                                                max={500}
                                                className="rule-pill-input"
                                                aria-label="Number of candles"
                                                value={
                                                    token.paramLookback ?? DEFAULT_LOOKBACK
                                                }
                                                onChange={(event) => {

                                                    const raw =
                                                        event.target.value;

                                                    handleUpdateParam(
                                                        token.id,
                                                        raw === ""
                                                            ? ""
                                                            : Math.round(Number(raw)),
                                                        "paramLookback"
                                                    );
                                                }}
                                            />

                                            <span className="rule-input-suffix">
                                                candles
                                            </span>

                                        </div>

                                    )}

                                    <button
                                        type="button"
                                        className="code-delete-btn"
                                        onClick={() =>
                                            handleRemoveToken(
                                                token.id
                                            )
                                        }
                                    >
                                        ×
                                    </button>

                                </div>

                            )
                        )}

                    </div>

                )}

            </div>

        </div>
    );
}