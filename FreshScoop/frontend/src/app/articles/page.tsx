'use client';

import React, { useState, useEffect } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Article, ArticleList, apiService } from '@/services/api';
import ArticleCard from '@/app/components/ArticleCard';
import Pagination from '@/app/components/Pagination';

export default function ArticlesPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  
  // Get page and feed from URL params
  const page = searchParams.get('page') ? parseInt(searchParams.get('page') || '1') : 1;
  const feedId = searchParams.get('feed') ? parseInt(searchParams.get('feed') || '0') : undefined;
  
  // State variables
  const [articles, setArticles] = useState<Article[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [totalPages, setTotalPages] = useState(1);
  
  // Load articles when component mounts or parameters change
  useEffect(() => {
    // Define function to load articles
    async function getArticles() {
      setLoading(true);
      setError(null);
      
      try {
        // Get the articles from API
        const articlesData = await apiService.getArticles(page, 12, feedId);
        
        // Make sure we have valid data
        if (articlesData && articlesData.items) {
          setArticles(articlesData.items);
          setTotalPages(articlesData.pages);
        } else {
          setArticles([]);
          setError('No articles found');
        }
      } catch (err) {
        console.error('Error loading articles:', err);
        setError('Failed to load articles. Please try again later.');
      } finally {
        setLoading(false);
      }
    }
    
    // Call the function
    getArticles();
  }, [page, feedId]);
  
  // Function to handle page changes
  function handlePageChange(newPage: number) {
    // Build the new URL with updated page parameter
    const params = new URLSearchParams();
    params.set('page', newPage.toString());
    
    // Add feed parameter if it exists
    if (feedId) {
      params.set('feed', feedId.toString());
    }
    
    // Navigate to the new URL
    router.push(`/articles?${params.toString()}`);
  }
  
  return (
    <div className="container mx-auto px-4 py-8">
      <h1 className="text-3xl font-bold mb-6 text-gray-900 dark:text-white">
        {feedId ? 'Feed Articles' : 'Latest Articles'}
      </h1>
      
      {/* Show loading spinner while fetching data */}
      {loading && (
        <div className="flex justify-center items-center h-64">
          <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
        </div>
      )}
      
      {/* Show error message if there was an error */}
      {!loading && error && (
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
          <span className="block sm:inline">{error}</span>
        </div>
      )}
      
      {/* Show message if no articles found */}
      {!loading && !error && articles.length === 0 && (
        <div className="text-center py-12">
          <h2 className="text-xl text-gray-600 dark:text-gray-300">No articles found</h2>
          <p className="mt-2 text-gray-500">Try changing your filters or check back later for new content.</p>
        </div>
      )}
      
      {/* Display articles grid */}
      {!loading && !error && articles.length > 0 && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {articles.map((article) => (
              <div key={article.id} className="h-full">
                <ArticleCard article={article} />
              </div>
            ))}
          </div>
          
          <Pagination
            currentPage={page}
            totalPages={totalPages}
            onPageChange={handlePageChange}
          />
        </>
      )}
    </div>
  );
} 