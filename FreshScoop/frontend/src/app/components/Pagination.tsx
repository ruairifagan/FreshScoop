'use client';

import React from 'react';

interface PaginationProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}

const Pagination: React.FC<PaginationProps> = ({ 
  currentPage, 
  totalPages, 
  onPageChange
}) => {
  // Don't show pagination if there's only one page
  if (totalPages <= 1) return null;
  
  // Create the array of page numbers to display
  // This approach is simpler and more direct
  const getPageNumbers = () => {
    // Will store our final list of pages and ellipses
    const result = [];
    
    // Always show first page
    result.push(1);
    
    // If we're beyond page 3, show an ellipsis after page 1
    if (currentPage > 3) {
      result.push('...');
    }
    
    // Add pages around the current page
    // Don't show them if they're the first or last page (we handle those separately)
    for (let i = currentPage - 1; i <= currentPage + 1; i++) {
      if (i > 1 && i < totalPages) {
        result.push(i);
      }
    }
    
    // If there are more pages after the current page range, add an ellipsis
    if (currentPage < totalPages - 2) {
      result.push('...');
    }
    
    // Always show the last page (if it's not already included)
    if (totalPages > 1) {
      result.push(totalPages);
    }
    
    return result;
  };
  
  // Get the list of pages to display
  const pageNumbers = getPageNumbers();
  
  return (
    <div className="flex justify-center items-center my-8">
      <nav className="flex items-center gap-1">
        {/* Previous page button */}
        <button
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage <= 1}
          className="inline-flex items-center px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md 
                   hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
          aria-label="Previous page"
        >
          &laquo; Prev
        </button>
        
        {/* Show page numbers and ellipses */}
        {pageNumbers.map((page, index) => {
          // If the page is a number
          if (typeof page === 'number') {
            return (
              <button
                key={index}
                onClick={() => onPageChange(page)}
                className={`inline-flex items-center px-4 py-2 text-sm font-medium rounded-md
                         ${currentPage === page
                           ? 'bg-blue-600 text-white'
                           : 'text-gray-700 bg-white border border-gray-300 hover:bg-gray-50'
                         }`}
                aria-current={currentPage === page ? 'page' : undefined}
              >
                {page}
              </button>
            );
          } 
          // If the page is an ellipsis
          else {
            return (
              <span key={index} className="px-2 py-2 text-gray-500">
                {page}
              </span>
            );
          }
        })}
        
        {/* Next page button */}
        <button
          onClick={() => onPageChange(currentPage + 1)}
          disabled={currentPage >= totalPages}
          className="inline-flex items-center px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md 
                   hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
          aria-label="Next page"
        >
          Next &raquo;
        </button>
      </nav>
    </div>
  );
};

export default Pagination; 