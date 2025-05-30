'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { topicsService, Topic, TopicCluster, LeaningStats, TopicSummary } from '@/services/topics';
import Link from 'next/link';
import ArticleCard from '@/app/components/ArticleCard';
import Pagination from '@/app/components/Pagination';
import LeaningStatsComponent from '@/app/components/LeaningStats';

interface Article {
  id: number;
  title: string;
  description: string;
  url: string;
  published_at: string;
  image_url?: string;
  author?: string;
  feed_id: number;
  created_at: string;
}

export default function TopicPage() {
  const params = useParams();
  const router = useRouter();
  const topicId = Number(params.id);
  
  const [topic, setTopic] = useState<Topic | null>(null);
  const [articles, setArticles] = useState<Article[]>([]);
  const [totalArticles, setTotalArticles] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [subtopics, setSubtopics] = useState<Topic[]>([]);
  const [hasFetchedSubtopics, setHasFetchedSubtopics] = useState(false);
  const [isTrendingTopic, setIsTrendingTopic] = useState(false);
  const [trendingClusters, setTrendingClusters] = useState<TopicCluster[]>([]);
  const [selectedCluster, setSelectedCluster] = useState<TopicCluster | null>(null);
  const [leaningStats, setLeaningStats] = useState<LeaningStats | null>(null);
  const [topicSummary, setTopicSummary] = useState<TopicSummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [activeSummaryTab, setActiveSummaryTab] = useState<'newspaper3k' | 'flant5'>('flant5');
  
  const articlesPerPage = 10;

  // Fetch topic details
  useEffect(() => {
    const fetchTopicDetails = async () => {
      if (isNaN(topicId)) {
        router.push('/topics');
        return;
      }
      
      setIsLoading(true);
      setError(null);
      
      try {
        // Check if this is a trending topic based on negative ID (legacy approach)
        if (topicId < 0) {
          setIsTrendingTopic(true);
          // For trending topics with negative IDs, we'll get the data from the trending endpoint
          const trendingResponse = await topicsService.getTrendingTopics(3, 10);
          // Find the trending topic that matches our negative ID (the index in the list)
          const trendingTopic = trendingResponse.items.find(t => t.id === topicId);
          
          if (trendingTopic) {
            setTopic(trendingTopic);
            
            // Get articles for this trending topic
            if (trendingResponse.trending_topic_articles && 
                trendingResponse.trending_topic_articles[topicId]) {
              setArticles(trendingResponse.trending_topic_articles[topicId]);
              setTotalArticles(trendingResponse.trending_topic_articles[topicId].length);
              setTotalPages(1);
            }
          } else {
            throw new Error("Trending topic not found");
          }
        } else {
          // Regular ID, get from the topic endpoint which can return either regular or trending topics
          const topicData = await topicsService.getTopic(topicId);
          setTopic(topicData);
          
          // Check if this is a trending topic based on the flag from the API
          if (topicData.is_trending_topic) {
            setIsTrendingTopic(true);
            
            // Get articles for the trending topic
            try {
              const articlesResponse = await topicsService.getTopicArticles(topicId, 1, 50);
              setArticles(articlesResponse.items);
              setTotalArticles(articlesResponse.total);
              setTotalPages(articlesResponse.pages);
            } catch (articlesErr) {
              console.error('Error fetching trending topic articles:', articlesErr);
            }
          } else {
            // It's a regular topic, get trending clusters for it
            try {
              const clustersResponse = await topicsService.getTopicTrendingClusters(topicId, 7, 5);
              if (clustersResponse.clusters && clustersResponse.clusters.length > 0) {
                setTrendingClusters(clustersResponse.clusters);
              }
            } catch (clusterErr) {
              console.error('Error fetching topic clusters:', clusterErr);
              // Non-critical, continue with regular topic display
            }
            
            // For this prototype, we'll consider topics with "parent" or "category" in the name as parent topics
            // In a real implementation, you'd have actual parent-child relationships in your data model
            const isParentTopic = topicData.name && (
              topicData.name.toLowerCase().includes('parent') || 
              topicData.name.toLowerCase().includes('category')
            );
            
            if (isParentTopic && !hasFetchedSubtopics) {
              // This is just a placeholder - in a real app, you'd fetch actual subtopics
              // based on a parent-child relationship in your database
              const allTopics = await topicsService.getTopics(1, 50);
              // Filter for topics that could be subtopics (e.g., they contain the parent topic name)
              const possibleSubtopics = allTopics.items.filter(
                t => t.id !== topicId && 
                    t.name && 
                    topicData.name && 
                    t.name.toLowerCase().includes(topicData.name.toLowerCase())
              );
              setSubtopics(possibleSubtopics);
              setHasFetchedSubtopics(true);
            }
          }
        }
      } catch (err) {
        console.error('Error fetching topic details:', err);
        setError('Failed to load topic details. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    };
    
    fetchTopicDetails();
  }, [topicId, router, hasFetchedSubtopics]);

  // Fetch articles for the topic
  useEffect(() => {
    const fetchArticles = async () => {
      if (!topic || isLoading) return;
      
      // If we've selected a cluster, or it's a trending topic, we already have the articles
      if (selectedCluster || (isTrendingTopic && articles.length > 0)) {
        return;
      }
      
      try {
        // For regular topics, use the normal endpoint
        if (!isTrendingTopic) {
          const skip = (currentPage - 1) * articlesPerPage;
          const response = await topicsService.getTopicArticles(topicId, currentPage, articlesPerPage);
          
          setArticles(response.items);
          setTotalArticles(response.total);
          setTotalPages(response.pages);
        }
      } catch (err) {
        console.error('Error fetching articles for topic:', err);
        setError('Failed to load articles. Please try again later.');
      }
    };
    
    fetchArticles();
  }, [topic, topicId, currentPage, isLoading, isTrendingTopic, selectedCluster, articles.length]);

  // Fetch leaning stats for the topic
  useEffect(() => {
    const fetchLeaningStats = async () => {
      if (!topic || isLoading) return;
      
      try {
        const stats = await topicsService.getTopicLeaningStats(topicId);
        setLeaningStats(stats);
      } catch (err) {
        console.error('Error fetching leaning stats for topic:', err);
        // Non-critical, don't set error state
      }
    };
    
    fetchLeaningStats();
  }, [topic, topicId, isLoading]);

  // Fetch summaries for trending topics or clusters
  const fetchTopicSummary = async () => {
    // Handle both trending topics and selected clusters
    // Ensure the ID is a number since the backend expects numeric IDs
    const summaryTopicId = selectedCluster ? Number(selectedCluster.id) : topicId;
    
    if (!summaryTopicId) return;
    
    try {
      setSummaryLoading(true);
      const summary = await topicsService.getTopicAnalysis(summaryTopicId);
      
      // Check if there's an error message
      if (summary.error) {
        setError(summary.error);
        return;
      }
      
      setTopicSummary(summary);
      
      // Default to flant5 tab if available, otherwise use newspaper3k
      if (!summary.flant5_summary && summary.newspaper3k_summary) {
        setActiveSummaryTab('newspaper3k');
      } else {
        setActiveSummaryTab('flant5');
      }
    } catch (err) {
      console.error('Error fetching topic summary:', err);
      setError('Unable to retrieve summaries for this topic.');
    } finally {
      setSummaryLoading(false);
    }
  };

  const handlePageChange = (page: number) => {
    setCurrentPage(page);
    window.scrollTo(0, 0);
  };

  // Handle cluster selection
  const handleClusterSelect = (cluster: TopicCluster) => {
    setSelectedCluster(cluster);
    setArticles(cluster.articles);
    setTotalArticles(cluster.articles.length);
    setTotalPages(1);
    // Reset summary when switching clusters
    setTopicSummary(null);
    setError(null);
  };

  // Clear cluster selection
  const handleClearCluster = () => {
    setSelectedCluster(null);
    setArticles([]);
    setTotalArticles(0);
    setTotalPages(0);
    setCurrentPage(1);
  };

  // Get the active summary based on selected tab
  const getActiveSummary = () => {
    if (!topicSummary) return null;
    
    if (activeSummaryTab === 'flant5' && topicSummary.flant5_summary) {
      return topicSummary.flant5_summary;
    } else if (activeSummaryTab === 'newspaper3k' && topicSummary.newspaper3k_summary) {
      return topicSummary.newspaper3k_summary;
    }
    
    return null;
  };

  if (isLoading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex justify-center items-center h-48">
          <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
        </div>
      </div>
    );
  }
  
  if (error || !topic) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded relative">
          {error || 'Topic not found'}
        </div>
        <div className="mt-4">
          <Link href="/topics" className="text-blue-600 hover:text-blue-800">
            ← Back to Topics
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-4">
        <Link href="/topics" className="text-blue-600 hover:text-blue-800">
          ← Back to Topics
        </Link>
      </div>
      
      <div className="lg:flex lg:gap-8">
        <div className="lg:w-2/3">
          <div className="mb-8">
            {isTrendingTopic && (
              <div className="inline-block bg-gradient-to-r from-purple-600 to-blue-500 text-white px-3 py-1 rounded-full text-sm font-bold mb-2">
                Trending Keyword Cluster
              </div>
            )}
            {selectedCluster && (
              <div className="inline-block bg-gradient-to-r from-green-600 to-teal-500 text-white px-3 py-1 rounded-full text-sm font-bold mb-2 mr-2">
                Keyword Cluster
              </div>
            )}
            <h1 className="text-3xl font-bold text-gray-900">
              {selectedCluster ? selectedCluster.name : topic.name}
            </h1>
            {(selectedCluster ? selectedCluster.description : topic.description) && (
              <p className="mt-2 text-lg text-gray-600">
                {selectedCluster ? selectedCluster.description : topic.description}
              </p>
            )}
            
            {selectedCluster && (
              <button 
                onClick={handleClearCluster}
                className="mt-4 text-blue-600 hover:text-blue-800 flex items-center"
              >
                <svg xmlns="http://www.w3.org/2000/svg" className="h-4 w-4 mr-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
                </svg>
                Back to {topic.name}
              </button>
            )}
          </div>
          
          {/* Summary section for trending topics and clusters */}
          {(isTrendingTopic || selectedCluster) && (
            <div className="mb-8">
              {!topicSummary && !summaryLoading && !error && (
                <div>
                  <button
                    onClick={fetchTopicSummary}
                    className="mb-4 bg-blue-600 hover:bg-blue-700 text-white py-2 px-4 rounded"
                  >
                    Check for AI Summary
                  </button>
                  <p className="text-sm text-gray-600">
                    Summaries are generated in the background shortly after topics are created. 
                    Click to check if a summary is available.
                  </p>
                </div>
              )}
              
              {summaryLoading && (
                <div className="bg-blue-50 p-4 rounded-lg border border-blue-200 mb-4 flex items-center justify-center">
                  <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mr-2"></div>
                  <p>Checking for summaries...</p>
                </div>
              )}
              
              {error && (
                <div className="bg-yellow-50 p-4 rounded-lg border border-yellow-200 mb-4">
                  <div className="text-yellow-800">
                    <p className="font-medium mb-1">
                      {error.includes("being generated") ? "Summary Status: Generating" :
                       error.includes("longer than expected") ? "Summary Status: Delayed" :
                       error.includes("may have failed") ? "Summary Status: Failed" : 
                       "Summary Not Available"}
                    </p>
                    <p>{error}</p>
                    {(error.includes("being generated") || error.includes("longer than expected")) && (
                      <button
                        onClick={fetchTopicSummary}
                        className="mt-3 bg-yellow-200 hover:bg-yellow-300 text-yellow-800 py-1 px-3 rounded text-sm"
                      >
                        Check Again
                      </button>
                    )}
                  </div>
                </div>
              )}
              
              {topicSummary && (
                <div className="mb-8 p-6 bg-blue-50 dark:bg-gray-800 rounded-lg border-l-4 border-blue-500">
                  <div className="flex border-b border-gray-200 mb-4">
                    {topicSummary.flant5_summary && (
                      <button
                        className={`py-2 px-4 font-medium ${
                          activeSummaryTab === 'flant5'
                            ? 'text-blue-600 border-b-2 border-blue-600'
                            : 'text-gray-500 hover:text-blue-500'
                        }`}
                        onClick={() => setActiveSummaryTab('flant5')}
                      >
                        AI Analysis
                      </button>
                    )}
                    {topicSummary.newspaper3k_summary && (
                      <button
                        className={`py-2 px-4 font-medium ${
                          activeSummaryTab === 'newspaper3k'
                            ? 'text-blue-600 border-b-2 border-blue-600'
                            : 'text-gray-500 hover:text-blue-500'
                        }`}
                        onClick={() => setActiveSummaryTab('newspaper3k')}
                      >
                        Source Summaries
                      </button>
                    )}
                  </div>
                  <div className="text-lg text-gray-900 dark:text-white leading-relaxed whitespace-pre-line">
                    {getActiveSummary()}
                  </div>
                  
                  {/* Show sentiment and bias info for flant5 tab */}
                  {activeSummaryTab === 'flant5' && topicSummary.flant5_sentiment && (
                    <div className="mt-4 text-sm">
                      <span className="bg-gray-200 text-gray-800 px-2 py-1 rounded mr-2">
                        Sentiment: {topicSummary.flant5_sentiment}
                      </span>
                      {topicSummary.flant5_bias && (
                        <span className="bg-gray-200 text-gray-800 px-2 py-1 rounded">
                          Political Leaning: {topicSummary.flant5_bias}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
          
          {!isTrendingTopic && trendingClusters.length > 0 && !selectedCluster && (
            <div className="mb-8">
              <h2 className="text-xl font-semibold text-gray-900 mb-4">Trending in {topic.name}</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {trendingClusters.map(cluster => (
                  <div 
                    key={cluster.id}
                    className="bg-gradient-to-br from-teal-500 to-green-600 text-white rounded-lg p-4 shadow-md hover:shadow-lg transition-shadow duration-200 cursor-pointer"
                    onClick={() => handleClusterSelect(cluster)}
                  >
                    <h3 className="text-lg font-semibold mb-1">{cluster.name}</h3>
                    <p className="text-sm text-white mb-2 line-clamp-2">
                      {cluster.description}
                    </p>
                    <div className="flex justify-between items-center text-xs">
                      <span>{cluster.article_count} articles</span>
                      <span>Score: {Math.round(cluster.score * 100)}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          
          {subtopics.length > 0 && !isTrendingTopic && !selectedCluster && (
            <div className="mb-8">
              <h2 className="text-xl font-semibold text-gray-900 mb-4">Related Subtopics</h2>
              <div className="flex flex-wrap gap-2">
                {subtopics.map(subtopic => (
                  <Link
                    key={subtopic.id}
                    href={`/topics/${subtopic.id}`}
                    className="bg-blue-100 text-blue-800 px-3 py-1 rounded-full text-sm font-medium hover:bg-blue-200"
                  >
                    {subtopic.name}
                  </Link>
                ))}
              </div>
            </div>
          )}
          
          {!subtopics.length && articles.length > 0 && !isTrendingTopic && !selectedCluster && (
            <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 mb-8">
              <h2 className="text-xl font-semibold text-gray-900 mb-2">Recent Developments</h2>
              <p className="text-gray-700">{getActiveSummary()}</p>
            </div>
          )}
          
          {isTrendingTopic && !topicSummary && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-8">
              <h2 className="text-xl font-semibold text-blue-950 mb-2">About This Trending Topic</h2>
              <p className="text-blue-950 mb-3">
                This is a dynamically generated trending topic based on keyword clustering. 
                It identifies articles that share significant keywords and were published close together in time, 
                indicating an emerging trend or news story.
              </p>
              <p className="text-blue-900 text-sm">
                <strong>Key terms:</strong> {topic.name}
              </p>
            </div>
          )}
          
          {selectedCluster && (
            <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-8">
              <h2 className="text-xl font-semibold text-green-950 mb-2">About This Keyword Cluster</h2>
              <p className="text-green-950 mb-3">
                This is a dynamically generated keyword cluster within the {topic.name} topic.
                These articles share significant keywords and were published close together in time.
              </p>
              <p className="text-green-900 text-sm">
                <strong>Key terms:</strong> {selectedCluster.keywords.join(', ')}
              </p>
            </div>
          )}
          
          <div className="mb-8">
            <h2 className="text-2xl font-semibold text-gray-900 mb-4">
              Articles {totalArticles > 0 ? `(${totalArticles})` : ''}
            </h2>
            
            {articles.length > 0 ? (
              <div className="space-y-6">
                {articles.map(article => (
                  <ArticleCard key={article.id} article={article} />
                ))}
                
                {totalPages > 1 && !selectedCluster && !isTrendingTopic && (
                  <div className="mt-8">
                    <Pagination 
                      currentPage={currentPage}
                      totalPages={totalPages}
                      onPageChange={handlePageChange}
                    />
                  </div>
                )}
              </div>
            ) : (
              <div className="bg-gray-50 border border-gray-200 rounded-lg p-8 text-center">
                <p className="text-gray-500">No articles found for this topic.</p>
              </div>
            )}
          </div>
        </div>
        
        <div className="lg:w-1/3">
          {leaningStats && leaningStats.articles_with_leaning > 0 && (
            <LeaningStatsComponent stats={leaningStats} />
          )}
        </div>
      </div>
    </div>
  );
} 