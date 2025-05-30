'use client';

import { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import { authService } from '@/services/auth';
import { Article, apiService } from '@/services/api';

export default function Header() {
  // State for menu and authentication
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isAdmin, setIsAdmin] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  
  // Search state
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Article[]>([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  // Check authentication on mount
  useEffect(() => {
    function checkAuth() {
      const isLoggedIn = authService.isAuthenticated();
      setIsAuthenticated(isLoggedIn);
      
      if (isLoggedIn) {
        authService.fetchCurrentUser().then(user => {
          setIsAdmin(user?.is_admin || false);
        });
      }
    }
    
    checkAuth();
  }, [pathname]);

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  // Search for articles when query changes
  useEffect(() => {
    // Only search if query is not empty
    if (searchQuery.trim() === '') {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }
    
    // Simple timeout to avoid too many requests
    const timer = setTimeout(() => {
      searchArticles();
    }, 300);
    
    // Cleanup the timeout on component unmount
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Function to search articles
  async function searchArticles() {
    try {
      const response = await apiService.searchArticles(searchQuery, 1, 5);
      setSearchResults(response.items);
      setShowDropdown(true);
    } catch (error) {
      console.error('Search error:', error);
    }
  }

  // Toggle mobile menu
  function toggleMenu() {
    setIsMenuOpen(!isMenuOpen);
  }

  // Handle logout
  async function handleLogout() {
    await authService.logout();
    router.push('/');
  }

  // Handle search input change
  function handleSearchChange(e: React.ChangeEvent<HTMLInputElement>) {
    setSearchQuery(e.target.value);
  }

  // Handle Enter key in search
  function handleSearchKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter') {
      router.push(`/articles/search?q=${encodeURIComponent(searchQuery)}`);
      setShowDropdown(false);
    }
  }

  // Handle article click in dropdown
  function handleArticleClick(articleId: number) {
    router.push(`/articles/${articleId}`);
    setShowDropdown(false);
    setSearchQuery('');
  }

  // Get navigation links based on auth status
  function getNavLinks() {
    const links = [
      { title: 'Articles', path: '/articles' },
      { title: 'Topics', path: '/topics' }
    ];
    
    if (isAuthenticated) {
      links.push({ title: 'Dashboard', path: '/dashboard' });
      if (isAdmin) {
        links.push({ title: 'Add RSS Feed', path: '/rssadder' });
      }
    } else {
      if (pathname !== '/auth/login') {
        links.push({ title: 'Login', path: '/auth/login' });
      }
      if (pathname !== '/auth/register') {
        links.push({ title: 'Register', path: '/auth/register' });
      }
    }
    
    return links;
  }

  const navLinks = getNavLinks();

  return (
    <header className="bg-white shadow-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between h-16">
          {/* Logo and Brand */}
          <div className="flex items-center">
            <div className="flex-shrink-0 flex items-center">
              <Link href={isAuthenticated ? '/dashboard' : '/'} className="flex items-center">
                <div className="h-10 w-auto mr-2 relative">
                  <Image 
                    src="/images/freshscooplogo.png?v=1" 
                    alt="FreshScoop Logo" 
                    width={40} 
                    height={40}
                    className="object-contain"
                    priority
                    unoptimized={true}
                  />
                </div>
                <span className="text-xl font-bold text-gray-900">FreshScoop</span>
              </Link>
            </div>
          </div>

          {/* Search Bar - Desktop */}
          <div className="hidden md:flex items-center flex-1 mx-6" ref={searchRef}>
            <div className="relative w-full max-w-md">
              <div className="relative">
                <input
                  type="text"
                  placeholder="Search articles..."
                  className="w-full px-4 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  value={searchQuery}
                  onChange={handleSearchChange}
                  onKeyDown={handleSearchKeyDown}
                  onFocus={() => {
                    if (searchResults.length > 0) {
                      setShowDropdown(true);
                    }
                  }}
                />
                <div className="absolute inset-y-0 right-0 pr-3 flex items-center pointer-events-none">
                  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                  </svg>
                </div>
              </div>
              
              {/* Search results dropdown */}
              {showDropdown && searchResults.length > 0 && (
                <div className="absolute z-20 w-full mt-1 bg-white rounded-md shadow-lg py-1 max-h-60 overflow-auto">
                  {searchResults.map((article) => (
                    <div
                      key={article.id}
                      className="px-4 py-2 hover:bg-gray-100 cursor-pointer"
                      onClick={() => handleArticleClick(article.id)}
                    >
                      <div className="font-medium text-gray-900">{article.title}</div>
                      {article.published_at && (
                        <div className="text-xs text-gray-500">
                          {new Date(article.published_at).toLocaleDateString()}
                        </div>
                      )}
                    </div>
                  ))}
                  <div className="px-4 py-2 text-center border-t">
                    <button
                      className="text-sm text-blue-600 hover:text-blue-800"
                      onClick={() => {
                        router.push(`/articles/search?q=${encodeURIComponent(searchQuery)}`);
                        setShowDropdown(false);
                      }}
                    >
                      See all results
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Desktop Navigation */}
          <div className="hidden sm:ml-6 sm:flex sm:items-center">
            <div className="flex space-x-4">
              {navLinks.map((link) => (
                <Link 
                  key={link.path} 
                  href={link.path}
                  className={`px-3 py-2 rounded-md text-sm font-medium ${
                    pathname === link.path
                      ? 'bg-blue-600 text-white'
                      : 'text-gray-700 hover:bg-gray-100'
                  }`}
                >
                  {link.title}
                </Link>
              ))}
              
              {isAuthenticated && (
                <button
                  onClick={handleLogout}
                  className="px-3 py-2 rounded-md text-sm font-medium text-gray-700 hover:bg-gray-100"
                >
                  Logout
                </button>
              )}
            </div>
          </div>

          {/* Mobile menu button */}
          <div className="flex items-center sm:hidden">
            <button
              type="button"
              className="inline-flex items-center justify-center p-2 rounded-md text-gray-700 hover:text-gray-900 hover:bg-gray-100 focus:outline-none"
              aria-controls="mobile-menu"
              aria-expanded="false"
              onClick={toggleMenu}
            >
              <span className="sr-only">Open main menu</span>
              {isMenuOpen ? (
                <svg className="block h-6 w-6" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              ) : (
                <svg className="block h-6 w-6" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile menu */}
      <div className={`sm:hidden fixed inset-0 z-40 ${isMenuOpen ? '' : 'pointer-events-none'}`}>
        {/* Overlay */}
        <div 
          className={`absolute inset-0 transition-all duration-300 ease-in-out ${isMenuOpen ? 'backdrop-blur-sm bg-white/10' : ''}`}
          style={{ opacity: isMenuOpen ? 1 : 0 }}
          onClick={toggleMenu}
        ></div>
        
        {/* Sidebar */}
        <div 
          className="absolute inset-y-0 left-0 w-64 bg-white shadow-lg transform transition-transform duration-300 ease-in-out"
          style={{ transform: isMenuOpen ? 'translateX(0)' : 'translateX(-100%)' }}
        >
          <div className="pt-5 pb-3 border-b border-gray-200">
            <div className="flex items-center px-4">
              <div className="flex-shrink-0">
                <Image 
                  src="/images/freshscooplogo.png?v=1" 
                  alt="FreshScoop Logo" 
                  width={40} 
                  height={40}
                  className="object-contain"
                  unoptimized={true}
                />
              </div>
              <div className="ml-3">
                <div className="text-base font-medium text-gray-800">FreshScoop</div>
              </div>
              <button 
                className="ml-auto rounded-md p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100"
                onClick={toggleMenu}
              >
                <svg className="h-6 w-6" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
          
          {/* Mobile Search */}
          <div className="px-4 py-3">
            <div className="relative">
              <input
                type="text"
                placeholder="Search articles..."
                className="w-full px-4 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                value={searchQuery}
                onChange={handleSearchChange}
                onKeyDown={handleSearchKeyDown}
              />
              <div className="absolute inset-y-0 right-0 pr-3 flex items-center pointer-events-none">
                <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
              </div>
            </div>
          </div>
          
          {/* Mobile Navigation Links */}
          <div className="pt-2 pb-3 space-y-1">
            {navLinks.map((link) => (
              <Link 
                key={link.path} 
                href={link.path}
                className={`block px-4 py-2 text-base font-medium ${
                  pathname === link.path
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-700 hover:bg-gray-100'
                }`}
              >
                {link.title}
              </Link>
            ))}
            
            {isAuthenticated && (
              <button
                onClick={handleLogout}
                className="block w-full text-left px-4 py-2 text-base font-medium text-gray-700 hover:bg-gray-100"
              >
                Logout
              </button>
            )}
          </div>
        </div>
      </div>
    </header>
  );
} 