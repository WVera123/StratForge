export default function ErrorModal({
    type = "error",
    title,
    message,
    onClose,
    onConfirm,
    confirmText = "Confirm",
    cancelText = "Cancel",
    isLoading = false
}) {
    if (!message) return null;

    const isConfirm = type === "confirm";

    return (
        <div
            className="sf-modal-backdrop"
            onClick={isLoading ? undefined : onClose}
        >
            <div
                className="sf-modal"
                role="alertdialog"
                aria-modal="true"
                aria-labelledby="error-modal-title"
                onClick={(event) => event.stopPropagation()}
            >
                <h2 id="error-modal-title">
                    {title || (isConfirm ? "Are you sure?" : "Something went wrong")}
                </h2>
                <p>{message}</p>

                <div className="sf-modal__actions">
                    {isConfirm && (
                        <button
                            type="button"
                            className="sf-button sf-button--secondary"
                            onClick={onClose}
                            disabled={isLoading}
                        >
                            {cancelText}
                        </button>
                    )}

                    <button
                        type="button"
                        className={isConfirm ? "sf-button sf-button--danger" : "sf-button sf-button--primary"}
                        onClick={isConfirm ? onConfirm : onClose}
                        disabled={isLoading}
                    >
                        {isLoading
                            ? "Deleting..."
                            : isConfirm
                                ? confirmText
                                : "Got it"}
                    </button>
                </div>

                <button
                    type="button"
                    className="sf-modal__dismiss"
                    onClick={onClose}
                    disabled={isLoading}
                    aria-label="Close modal"
                >
                    ×
                </button>
            </div>
        </div>
    );
}
