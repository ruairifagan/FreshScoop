'use client';

import { useState, useEffect } from 'react';
import { topicsService } from '@/services/topics';
import Link from 'next/link';

export default function DebugSummariesPage() {
  const [topics, setTopics] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchTopics = async () => {
      setIsLoading(true);
      setError(null);
      
      try {
        const response = await topicsService.getTopicsWithSummaries();
        setTopics(response.topics);
      } catch (err) {
        console.error('Error fetching topics with summaries:', err);
        setError('Failed to load topics with summaries. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    };
    
    fetchTopics();
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">Debug: Topics with Summaries</h1>
      
      {isLoading ? (
        <div className="flex justify-center items-center h-48">
          <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : error ? (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded relative">
          {error}
        </div>
      ) : (
        <>
          <div className="mb-4">
            <p className="text-gray-700">
              Found {topics.length} topics with summaries. Click on a topic to view its details.
            </p>
          </div>
          
          <div className="overflow-x-auto">
            <table className="min-w-full bg-white border border-gray-200">
              <thead>
                <tr className="bg-gray-100">
                  <th className="py-3 px-4 text-left font-medium text-gray-700">ID</th>
                  <th className="py-3 px-4 text-left font-medium text-gray-700">Name</th>
                  <th className="py-3 px-4 text-left font-medium text-gray-700">Type</th>
                  <th className="py-3 px-4 text-left font-medium text-gray-700">Created</th>
                  <th className="py-3 px-4 text-left font-medium text-gray-700">Summaries</th>
                  <th className="py-3 px-4 text-left font-medium text-gray-700">Actions</th>
                </tr>
              </thead>
              <tbody>
                {topics.map((topic) => (
                  <tr key={topic.id} className="border-t border-gray-200 hover:bg-gray-50">
                    <td className="py-3 px-4">{topic.id}</td>
                    <td className="py-3 px-4">{topic.name}</td>
                    <td className="py-3 px-4">
                      <span className={`inline-block px-2 py-1 text-xs rounded-full ${
                        topic.topic_type === 'global' ? 'bg-blue-100 text-blue-800' : 'bg-green-100 text-green-800'
                      }`}>
                        {topic.topic_type}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      {new Date(topic.created_at).toLocaleString()}
                    </td>
                    <td className="py-3 px-4">
                      {topic.has_newspaper3k && (
                        <span className="inline-block bg-yellow-100 text-yellow-800 px-2 py-1 text-xs rounded-full mr-1">
                          newspaper3k
                        </span>
                      )}
                      {topic.has_flant5 && (
                        <span className="inline-block bg-purple-100 text-purple-800 px-2 py-1 text-xs rounded-full">
                          flant5
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <Link 
                        href={`/topics/${topic.id}`}
                        className="text-blue-600 hover:text-blue-800"
                      >
                        View Topic
                      </Link>
                    </td>
                  </tr>
                ))}
                
                {topics.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-gray-500">
                      No topics with summaries found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
} 