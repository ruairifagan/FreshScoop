'use client';

import React, { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { format } from 'date-fns';
import { Article, Feed, apiService, getOrganizationLogoUrl } from '@/services/api';
import RelatedTopics from '@/app/components/RelatedTopics';

export default function ArticleDetailPage() {
  const params = useParams();
  const router = useRouter();
  const articleId = parseInt(params.id as string, 10);
  
  // State
  const [article, setArticle] = useState<Article | null>(null);
  const [feed, setFeed] = useState<Feed | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [activeSummaryTab, setActiveSummaryTab] = useState<'newspaper3k' | 'flant5'>('flant5');
  const [relatedArticles, setRelatedArticles] = useState<Article[]>([]);
  const [relatedLoading, setRelatedLoading] = useState<boolean>(false);
  
  // Load article on mount
  useEffect(() => {
    async function loadArticle() {
      if (isNaN(articleId)) {
        setError('Invalid article ID');
        setLoading(false);
        return;
      }
      
      setLoading(true);
      setError(null);
      
      try {
        const articleData = await apiService.getArticle(articleId);
        if (!articleData) {
          setError('Article not found');
        } else {
          // Debug the article data
          console.log('Article data received:', articleData);
          console.log('flant5_summary:', articleData.flant5_summary);
          console.log('flant5_sentiment:', articleData.flant5_sentiment);
          console.log('flant5_bias:', articleData.flant5_bias);
          console.log('newspaper3k_summary:', articleData.newspaper3k_summary);
          
          setArticle(articleData);
          
          // Default to newspaper3k tab if flant5 is not available
          if (!articleData.flant5_summary && articleData.newspaper3k_summary) {
            setActiveSummaryTab('newspaper3k');
          }
          
          // Load feed data to get organization info
          try {
            const feedData = await apiService.getFeed(articleData.feed_id);
            setFeed(feedData);
          } catch (feedErr) {
            console.error('Error loading feed information:', feedErr);
          }
          
          // Load related articles
          loadRelatedArticles(articleData.id);
        }
      } catch (err) {
        setError('Failed to load article. Please try again later.');
        console.error('Error loading article:', err);
      } finally {
        setLoading(false);
      }
    }
    
    loadArticle();
  }, [articleId]);
  
  // Load related articles
  const loadRelatedArticles = async (id: number) => {
    setRelatedLoading(true);
    try {
      const relatedData = await apiService.getRelatedArticles(id, 10);
      setRelatedArticles(relatedData.items || []);
      console.log('Related articles loaded:', relatedData.items.length);
    } catch (err) {
      console.error('Error loading related articles:', err);
    } finally {
      setRelatedLoading(false);
    }
  };
  
  // Format date
  const formatPublishedDate = (dateString?: string) => {
    if (!dateString) return 'Unknown date';
    try {
      return format(new Date(dateString), 'MMMM d, yyyy');
    } catch (e) {
      return 'Invalid date';
    }
  };
  
  // Back to feed
  const handleBackClick = () => {
    router.back();
  };
  
  // Loading state
  if (loading) {
    return (
      <div className="container mx-auto px-4 py-16 flex justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
      </div>
    );
  }
  
  // Error state
  if (error) {
    return (
      <div className="container mx-auto px-4 py-16">
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
          <span className="block sm:inline">{error}</span>
        </div>
        <button
          onClick={handleBackClick}
          className="mt-8 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          &larr; Back to articles
        </button>
      </div>
    );
  }
  
  // If article not found (should not happen with error handling above)
  if (!article) {
    return <div className="container mx-auto px-4 py-16">Article not found</div>;
  }

  // Get organization name and image
  const orgName = feed?.organization?.name || feed?.title || 'Unknown Source';
  const hasOrgLogo = feed?.organization?.id !== undefined;
  const orgLogoUrl = hasOrgLogo ? getOrganizationLogoUrl(feed!.organization!.id) : null;
  
  // Check if we have any of the new summaries
  const hasNewSummaries = Boolean(article.newspaper3k_summary || article.flant5_summary);
  const hasFlant5Summary = Boolean(article.flant5_summary);
  const hasNewspaper3kSummary = Boolean(article.newspaper3k_summary);
  
  // Get the active summary based on selected tab
  const getActiveSummary = () => {
    if (activeSummaryTab === 'flant5' && article.flant5_summary) {
      return article.flant5_summary;
    } else if (activeSummaryTab === 'newspaper3k' && article.newspaper3k_summary) {
      return article.newspaper3k_summary;
    }
    // Fallback to original summary if no new summaries are available
    return article.summary;
  };
  
  return (
    <div className="container mx-auto px-4 py-8 max-w-4xl">
      {/* Back button */}
      <button
        onClick={handleBackClick}
        className="mb-6 text-blue-600 hover:underline flex items-center"
      >
        &larr; Back to articles
      </button>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Main content area - 2/3 width on md+ screens */}
        <div className="md:col-span-2">
          {/* Article header with organization branding */}
          <header className="mb-8">
            <div className="flex items-center mb-4">
              {hasOrgLogo && (
                <div className="relative h-12 w-12 mr-3 rounded-full overflow-hidden border border-gray-200">
                  <Image
                    src={orgLogoUrl || '/images/placeholder-image.jpg'}
                    alt={orgName}
                    className="object-cover"
                    fill
                  />
                </div>
              )}
              
              <div>
                <h2 className="text-lg font-semibold text-blue-600">{orgName}</h2>
                {feed?.url && (
                  <a 
                    href={feed.url} 
                    target="_blank" 
                    rel="noopener noreferrer"
                    className="text-sm text-gray-500 hover:underline"
                  >
                    Visit source
                  </a>
                )}
              </div>
            </div>
            
            <h1 className="text-3xl md:text-4xl font-bold text-gray-900 dark:text-white mb-4">
              {article.title}
            </h1>
          </header>
          
          {/* Article image */}
          {article.image_url && (
            <div className="relative h-64 md:h-96 w-full mb-8 overflow-hidden rounded-lg">
              <Image
                src={article.image_url}
                alt={article.title}
                className="object-cover"
                fill
              />
            </div>
          )}
          
          {/* Article summaries with tabs */}
          {hasNewSummaries && (
            <div className="mb-8 p-6 bg-blue-50 dark:bg-gray-800 rounded-lg border-l-4 border-blue-500">
              <div className="flex border-b border-gray-200 mb-4">
                {hasFlant5Summary && (
                  <button
                    className={`py-2 px-4 font-medium ${
                      activeSummaryTab === 'flant5'
                        ? 'text-blue-600 border-b-2 border-blue-600'
                        : 'text-gray-500 hover:text-blue-500'
                    }`}
                    onClick={() => setActiveSummaryTab('flant5')}
                  >
                    AI Summary
                  </button>
                )}
                {hasNewspaper3kSummary && (
                  <button
                    className={`py-2 px-4 font-medium ${
                      activeSummaryTab === 'newspaper3k'
                        ? 'text-blue-600 border-b-2 border-blue-600'
                        : 'text-gray-500 hover:text-blue-500'
                    }`}
                    onClick={() => setActiveSummaryTab('newspaper3k')}
                  >
                    Quick Summary
                  </button>
                )}
              </div>
              <div className="text-lg text-gray-700 dark:text-gray-300 leading-relaxed">
                {getActiveSummary()}
              </div>
            </div>
          )}
          
          {/* Fallback to original summary if no new summaries */}
          {!hasNewSummaries && article.summary && (
            <div className="mb-8 p-6 bg-blue-50 dark:bg-gray-800 rounded-lg border-l-4 border-blue-500">
              <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-3">Summary</h2>
              <p className="text-lg text-gray-700 dark:text-gray-300 leading-relaxed">
                {article.summary}
              </p>
            </div>
          )}
          
          {/* Article description if no summary is available */}
          {!article.summary && !hasNewSummaries && article.description && (
            <div className="mb-6 text-lg font-semibold text-gray-700 dark:text-gray-300">
              {article.description}
            </div>
          )}
          
          {/* Divider before full article content */}
          <div className="mb-8 border-t-2 border-gray-200 dark:border-gray-700 pt-8">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">Full Article</h2>
          </div>
          
          {/* Article content */}
          <div className="prose max-w-none prose-lg dark:prose-invert">
            {article.content ? (
              <div dangerouslySetInnerHTML={{ __html: article.content }} />
            ) : (
              <p className="text-gray-600 dark:text-gray-400">
                No content available. Please visit the original article for full content.
              </p>
            )}
          </div>
          
          {/* Link to source */}
          <div className="mt-8 pt-6 border-t border-gray-200 dark:border-gray-700">
            <a
              href={article.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-block px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              Read full article on original site
            </a>
          </div>
          
          {/* Related Articles Section */}
          <div className="mt-12 pt-8 border-t-2 border-gray-200 dark:border-gray-700">
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">Related Articles</h2>
            
            {relatedLoading ? (
              <div className="flex justify-center py-8">
                <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-blue-500"></div>
              </div>
            ) : relatedArticles.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {relatedArticles.map(relatedArticle => (
                  <Link 
                    href={`/articles/${relatedArticle.id}`} 
                    key={relatedArticle.id}
                    className="block p-4 bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 hover:shadow-md transition-shadow"
                  >
                    <h3 className="font-semibold text-lg mb-2 line-clamp-2">{relatedArticle.title}</h3>
                    <div className="flex justify-between items-center mt-2 text-sm text-gray-500">
                      <span>{relatedArticle.published_at ? formatPublishedDate(relatedArticle.published_at) : 'Unknown date'}</span>
                      <span className="text-blue-600">Read article →</span>
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <p className="text-gray-600 dark:text-gray-400 py-4">No related articles found.</p>
            )}
          </div>
        </div>
        
        {/* Sidebar - 1/3 width on md+ screens */}
        <div className="md:col-span-1">
          <div className="sticky top-4 bg-white dark:bg-gray-900 p-4 rounded-lg border border-gray-200 dark:border-gray-700 shadow-sm">
            <h3 className="text-lg font-bold mb-4 border-b pb-2">Article Information</h3>
            
            <div className="space-y-3">
              {article.author && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Author</span>
                  <span>{article.author}</span>
                </div>
              )}
              
              {article.published_at && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Published</span>
                  <span>{formatPublishedDate(article.published_at)}</span>
                </div>
              )}
              
              {/* Display article topics using the RelatedTopics component that doesn't make API calls */}
              <RelatedTopics 
                topics={article.topics} 
                trendingTopics={article.trending_topics}
              />
              
              {/* Display article category if available */}
              {article.categories && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Category</span>
                  <span className="inline-block bg-gray-200 dark:bg-gray-700 px-2 py-1 rounded-full text-sm">
                    {(() => {
                      try {
                        const categoryData = JSON.parse(article.categories);
                        return categoryData && categoryData.length > 0 ? categoryData[0].name : "Uncategorized";
                      } catch {
                        return "Uncategorized";
                      }
                    })()}
                  </span>
                </div>
              )}
              
              {/* Political bias if available */}
              {article.flant5_bias && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Political Bias</span>
                  <span className="inline-block bg-purple-100 dark:bg-purple-900 px-2 py-1 rounded-full text-sm">
                    {article.flant5_bias}
                  </span>
                </div>
              )}
              
              {/* Sentiment analysis if available */}
              {article.flant5_sentiment && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Sentiment</span>
                  <span className={`inline-block px-2 py-1 rounded-full text-sm ${
                    article.flant5_sentiment.toLowerCase().includes('positive') 
                      ? 'bg-green-100 dark:bg-green-900' 
                      : article.flant5_sentiment.toLowerCase().includes('negative')
                        ? 'bg-red-100 dark:bg-red-900'
                        : 'bg-gray-100 dark:bg-gray-800'
                  }`}>
                    {article.flant5_sentiment}
                  </span>
                </div>
              )}
              
              {/* Feed category if available (as fallback) */}
              {!article.categories && feed?.category && (
                <div>
                  <span className="font-semibold block text-sm text-gray-500">Feed Category</span>
                  <span>{feed.category}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
} 