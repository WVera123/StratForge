
import { useState, useEffect, useMemo } from "react";

const EMPTY_ITEMS = [];

export default function usePagination({
    items = EMPTY_ITEMS,
    pageSize = 10,
}) {
    const [currentPage, setCurrentPage] = useState(1);

    const totalItems = items.length;
    const totalPages = Math.ceil(totalItems / pageSize);

    // Reset pagination when the underlying item list changes.
    useEffect(() => {
        setCurrentPage(1);
    }, [items]);

    // Keep the current page valid if items are removed.
    const safeCurrentPage = Math.min(
        currentPage,
        Math.max(totalPages, 1)
    );

    useEffect(() => {
        if (currentPage !== safeCurrentPage) {
            setCurrentPage(safeCurrentPage);
        }
    }, [currentPage, safeCurrentPage]);

    const paginatedItems = useMemo(() => {
        const startIndex = (safeCurrentPage - 1) * pageSize;

        return items.slice(
            startIndex,
            startIndex + pageSize
        );
    }, [items, safeCurrentPage, pageSize]);

    const startIndex =
        totalItems === 0
            ? 0
            : (safeCurrentPage - 1) * pageSize + 1;

    const endIndex = Math.min(
        safeCurrentPage * pageSize,
        totalItems
    );

    const goToPage = (page) => {
        setCurrentPage((previousPage) => {
            const nextPage =
                typeof page === "function"
                    ? page(previousPage)
                    : page;

            return Math.max(
                1,
                Math.min(nextPage, Math.max(totalPages, 1))
            );
        });
    };

    return {
        currentPage: safeCurrentPage,
        totalPages,
        totalItems,
        paginatedItems,
        startIndex,
        endIndex,
        goToPage,
        hasPreviousPage: safeCurrentPage > 1,
        hasNextPage: safeCurrentPage < totalPages,
        hasPagination: totalPages > 1,
    };
}
