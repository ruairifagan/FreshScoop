'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { authService } from '@/services/auth';
import { User } from '@/services/auth';
import { topicsService, Topic } from '@/services/topics';
import { Article, apiService } from '@/services/api';
import ArticleCard from '@/app/components/ArticleCard';
import Link from 'next/link';

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [trendingTopics, setTrendingTopics] = useState<Topic[]>([]);
  const [latestArticles, setLatestArticles] = useState<Article[]>([]);
  const [articlesLoading, setArticlesLoading] = useState(true);
  const [topicsLoading, setTopicsLoading] = useState(true);

  // Load user data when component mounts
  useEffect(() => {
    // Function to get user data
    async function getUser() {
      // Redirect if not logged in
      if (!authService.isAuthenticated()) {
        router.push('/');
        return;
      }

      // Try to get user data
      try {
        const userData = await authService.fetchCurrentUser();
        if (userData) {
          setUser(userData);
        } else {
          // No user data, so log out and redirect
          authService.logout();
          router.push('/');
        }
      } catch (error) {
        console.error('Error getting user:', error);
        authService.logout();
        router.push('/');
      } finally {
        setLoading(false);
      }
    }

    getUser();
  }, [router]);

  // Load trending topics
  useEffect(() => {
    // Function to load trending topics
    async function getTrendingTopics() {
      setTopicsLoading(true);
      
      try {
        // Get 6 trending topics from the last 3 days
        const topicsData = await topicsService.getTrendingTopics(3, 6);
        setTrendingTopics(topicsData.items);
      } catch (error) {
        console.error('Error getting trending topics:', error);
      } finally {
        setTopicsLoading(false);
      }
    }
    
    getTrendingTopics();
  }, []);

  // Load latest articles
  useEffect(() => {
    // Function to load articles
    async function getArticles() {
      setArticlesLoading(true);
      
      try {
        // Get 6 latest articles
        const articlesData = await apiService.getArticles(1, 6);
        setLatestArticles(articlesData.items);
      } catch (error) {
        console.error('Error getting articles:', error);
      } finally {
        setArticlesLoading(false);
      }
    }
    
    getArticles();
  }, []);

  // Function to handle logout
  function handleLogout() {
    authService.logout();
    router.push('/');
  }

  // Show loading spinner while loading user data
  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-pulse flex space-x-4">
          <div className="rounded-full bg-blue-400 h-12 w-12"></div>
          <div className="flex-1 space-y-4 py-1">
            <div className="h-4 bg-blue-400 rounded w-3/4"></div>
            <div className="space-y-2">
              <div className="h-4 bg-blue-400 rounded"></div>
              <div className="h-4 bg-blue-400 rounded w-5/6"></div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Don't render anything if no user
  if (!user) {
    return null;
  }

  return (
    <div className="bg-gray-50 py-8">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Welcome section */}
        <div className="bg-white shadow rounded-lg p-6 mb-8">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">
                Welcome back, {user.name}!
              </h1>
              <p className="mt-1 text-sm text-gray-500">
                Here's your personalized FreshScoop feed.
              </p>
            </div>
            <div className="flex space-x-4 mt-4 md:mt-0">
              {/* Show admin buttons if user is admin */}
              {user.is_admin && (
                <>
                  <button
                    onClick={() => router.push('/rssadder')}
                    className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700"
                  >
                    Manage RSS Feeds
                  </button>
                  <button
                    onClick={() => router.push('/organizations')}
                    className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700"
                  >
                    View Organizations
                  </button>
                </>
              )}
              <button
                onClick={handleLogout}
                className="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>

        {/* Trending Topics */}
        <div className="mb-8">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold text-gray-900">Trending Topics</h2>
            <Link href="/topics" className="text-blue-600 hover:text-blue-800 text-sm font-medium">
              View All Topics
            </Link>
          </div>
          
          {/* Show loading spinner, topics, or empty message */}
          {topicsLoading ? (
            <div className="flex justify-center items-center h-48">
              <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
            </div>
          ) : trendingTopics.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {trendingTopics.map((topic: Topic) => (
                <Link
                  key={topic.id}
                  href={`/topics/${topic.id}`}
                  className="bg-gradient-to-br from-blue-500 to-indigo-600 text-white rounded-lg p-6 shadow-md hover:shadow-lg transition-shadow duration-200"
                >
                  <h3 className="text-xl font-semibold mb-2">{topic.name}</h3>
                  {topic.description && (
                    <p className="text-white mb-2">
                      {topic.description.length > 100
                        ? `${topic.description.substring(0, 100)}...`
                        : topic.description}
                    </p>
                  )}
                </Link>
              ))}
            </div>
          ) : (
            <div className="bg-white shadow rounded-lg p-6 text-center">
              <p className="text-gray-500">No trending topics available at the moment.</p>
            </div>
          )}
        </div>

        {/* Latest Articles */}
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold text-gray-900">Latest News</h2>
            <Link href="/articles" className="text-blue-600 hover:text-blue-800 text-sm font-medium">
              View All Articles
            </Link>
          </div>
          
          {/* Show loading spinner, articles, or empty message */}
          {articlesLoading ? (
            <div className="flex justify-center items-center h-48">
              <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
            </div>
          ) : latestArticles.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {latestArticles.map((article: Article) => (
                <div key={article.id} className="h-full">
                  <ArticleCard article={article} />
                </div>
              ))}
            </div>
          ) : (
            <div className="bg-white shadow rounded-lg p-6 text-center">
              <p className="text-gray-500">No articles available at the moment.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
} 