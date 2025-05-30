'use client';

import { useState, useEffect } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { topicsService, Topic } from '@/services/topics';
import Link from 'next/link';
import Pagination from '@/app/components/Pagination';

export default function TopicSearchPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const query = searchParams.get('q') || '';
  
  const [topics, setTopics] = useState<Topic[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalTopics, setTotalTopics] = useState(0);
  
  const topicsPerPage = 12;

  useEffect(() => {
    if (!query) {
      router.push('/topics');
      return;
    }
    
    const fetchTopics = async () => {
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await topicsService.searchTopics(query, currentPage, topicsPerPage);
        setTopics(response.items);
        setTotalTopics(response.total);
        setTotalPages(response.pages);
      } catch (err) {
        console.error('Error searching topics:', err);
        setError('Failed to search topics. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    };
    
    fetchTopics();
  }, [query, currentPage, router]);

  const handlePageChange = (page: number) => {
    setCurrentPage(page);
    window.scrollTo(0, 0);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-4">
        <Link href="/topics" className="text-blue-600 hover:text-blue-800">
          ← Back to Topics
        </Link>
      </div>
      
      <h1 className="text-3xl font-bold text-gray-900 mb-2">Topic Search Results</h1>
      <p className="text-gray-600 mb-8">
        {isLoading ? 'Searching...' : 
         totalTopics > 0 ? `Found ${totalTopics} ${totalTopics === 1 ? 'topic' : 'topics'} for "${query}"` : 
         `No topics found for "${query}"`}
      </p>
      
      {isLoading ? (
        <div className="flex justify-center items-center h-48">
          <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : error ? (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded relative">
          {error}
        </div>
      ) : topics.length > 0 ? (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {topics.map((topic: Topic) => (
              <Link
                key={topic.id}
                href={`/topics/${topic.id}`}
                className="bg-white border border-gray-200 rounded-lg p-6 shadow-sm hover:shadow-md transition-shadow duration-200"
              >
                <h2 className="text-xl font-semibold text-gray-900 mb-2">{topic.name}</h2>
                {topic.description && (
                  <p className="text-gray-800">
                    {topic.description.length > 120
                      ? `${topic.description.substring(0, 120)}...`
                      : topic.description}
                  </p>
                )}
              </Link>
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
      ) : (
        <div className="bg-gray-50 border border-gray-200 rounded-lg p-8 text-center">
          <p className="text-gray-500">No topics found matching your search.</p>
          <p className="text-gray-500 mt-2">Try different keywords or browse all topics.</p>
        </div>
      )}
    </div>
  );
} 