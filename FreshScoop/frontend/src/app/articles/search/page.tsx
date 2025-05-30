'use client';

import { useState, useEffect } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Article, ArticleList, apiService } from '@/services/api';
import ArticleCard from '@/app/components/ArticleCard';
import Pagination from '@/app/components/Pagination';

export default function ArticleSearchPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const query = searchParams.get('q') || '';
  
  const [articles, setArticles] = useState<Article[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalArticles, setTotalArticles] = useState(0);
  
  const articlesPerPage = 12;

  useEffect(() => {
    if (!query) {
      router.push('/articles');
      return;
    }
    
    const fetchArticles = async () => {
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await apiService.searchArticles(query, currentPage, articlesPerPage);
        setArticles(response.items);
        setTotalArticles(response.total);
        setTotalPages(response.pages);
      } catch (err) {
        console.error('Error searching articles:', err);
        setError('Failed to search articles. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    };
    
    fetchArticles();
  }, [query, currentPage, router]);

  const handlePageChange = (page: number) => {
    setCurrentPage(page);
    window.scrollTo(0, 0);
  };

  return (
    <div className="container mx-auto px-4 py-8">
      <h1 className="text-3xl font-bold mb-2 text-gray-900 dark:text-white">
        Search Results
      </h1>
      
      <p className="text-lg text-gray-600 dark:text-gray-300 mb-6">
        Showing results for "{query}"
      </p>
      
      {isLoading ? (
        <div className="flex justify-center items-center h-64">
          <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
        </div>
      ) : error ? (
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
          <span className="block sm:inline">{error}</span>
        </div>
      ) : articles.length === 0 ? (
        <div className="text-center py-12 bg-gray-50 rounded-lg border border-gray-200">
          <h2 className="text-xl text-gray-600 dark:text-gray-300">No articles found</h2>
          <p className="mt-2 text-gray-500">Try using different search terms</p>
        </div>
      ) : (
        <>
          <div className="mb-4 text-gray-600">
            Found {totalArticles} {totalArticles === 1 ? 'article' : 'articles'} matching your search
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {articles.map((article) => (
              <div key={article.id} className="h-full">
                <ArticleCard article={article} />
              </div>
            ))}
          </div>
          
          {totalPages > 1 && (
            <div className="mt-8">
              <Pagination
                currentPage={currentPage}
                totalPages={totalPages}
                onPageChange={handlePageChange}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
} 