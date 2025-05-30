'use client';

import { useEffect, useState, useRef } from 'react';
import { useRouter } from 'next/navigation';
import Image from 'next/image';
import { authService } from '@/services/auth';
import { apiService, Organization, FeedCreateParams, getOrganizationLogoUrl } from '@/services/api';
import rssValidator from '@/services/rssValidator';

interface ExtendedFeedCreateParams extends FeedCreateParams {
  organization_logo?: File | null;
}

export default function RSSAdderPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [formData, setFormData] = useState<ExtendedFeedCreateParams>({
    title: '',
    url: '',
    description: '',
    organization_type: 'new',
    organization_id: '',
    organization_name: '',
    organization_logo: null
  });
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [validatingRss, setValidatingRss] = useState(false);
  const [showSuccessModal, setShowSuccessModal] = useState(false);
  const [addedFeedDetails, setAddedFeedDetails] = useState<any>(null);
  const [isClosingModal, setIsClosingModal] = useState(false);

  useEffect(() => {
    async function checkAuth() {
      // Check if user is authenticated
      if (!authService.isAuthenticated()) {
        console.log("User is not authenticated. Redirecting to login page.");
        router.push('/');
        return;
      }

      try {
        // Fetch current user to validate token
        const currentUser = await authService.fetchCurrentUser();
        
        if (!currentUser) {
          console.error("Failed to fetch current user. Token may be invalid.");
          // Clear invalid token and redirect to login
          authService.logout();
          router.push('/');
          return;
        }
        
        // Check if user is admin
        if (!currentUser.is_admin) {
          console.log("User is not an admin. Redirecting to dashboard.");
          router.push('/dashboard');
          return;
        }

        // User is authenticated and admin
        console.log("User is authenticated and admin. Loading organizations...");
        setLoading(false);
        
        // Load organizations
        try {
          const orgsData = await apiService.getOrganizations();
          console.log("Organizations loaded:", orgsData);
          setOrganizations(orgsData || []);
        } catch (error) {
          console.error('Failed to load organizations:', error);
        }
      } catch (error) {
        console.error("Error during authentication check:", error);
        // Handle any other errors
        authService.logout();
        router.push('/');
      }
    }

    checkAuth();
  }, [router]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
    
    // Reset logo preview if changing from new to existing organization
    if (name === 'organization_type' && value === 'existing') {
      setLogoPreview(null);
      setFormData(prev => ({ ...prev, organization_logo: null }));
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] || null;
    setFormData(prev => ({ ...prev, organization_logo: file }));
    
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        setLogoPreview(reader.result as string);
      };
      reader.readAsDataURL(file);
    } else {
      setLogoPreview(null);
    }
  };

  const handleRemoveLogo = () => {
    setLogoPreview(null);
    setFormData(prev => ({ ...prev, organization_logo: null }));
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const testRssFeed = async () => {
    try {
      // Basic URL validation
      try {
        new URL(formData.url);
      } catch (e) {
        setError('Please enter a valid URL including http:// or https://');
        return false;
      }

      setValidatingRss(true);
      setError('');
      setSuccess(''); // Clear any previous success message
      
      // Call the backend RSS validator
      const result = await rssValidator.validateRssFeed(formData.url);
      
      // Check which property exists in the result
      if ('valid' in result && result.valid) {
        let successMsg = `Valid ${result.feed_type || 'RSS'} feed found! `;
        if (result.entry_count !== undefined) {
          successMsg += `Contains ${result.entry_count} entries.`;
        }
        // Check if exists_in_database property exists before accessing it
        if ('exists_in_database' in result && result.exists_in_database) {
          successMsg += ` Note: This feed already exists in the database.`;
        }
        
        setSuccess(successMsg);
        setError(''); // Ensure no error is displayed
        setTimeout(() => setSuccess(''), 7000);
        return true;
      } else if ('is_valid' in result && result.is_valid) {
        let successMsg = `Valid ${('feed_type' in result && result.feed_type) || 'RSS'} feed found! `;
        if ('item_count' in result && result.item_count !== undefined) {
          successMsg += `Contains ${result.item_count} entries.`;
        }
        
        setSuccess(successMsg);
        setError(''); // Ensure no error is displayed
        setTimeout(() => setSuccess(''), 7000);
        return true;
      } else {
        // Get message from either format using proper type checking
        let errorMessage = 'The URL does not appear to be a valid RSS feed';
        
        if ('message' in result && result.message) {
          errorMessage = result.message;
        } else if ('error' in result && result.error && typeof result.error === 'string') {
          errorMessage = result.error;
        }
        
        setError(`RSS feed validation failed: ${errorMessage}`);
        setSuccess(''); // Ensure no success message is displayed
        return false;
      }
    } catch (error) {
      setError(`Error validating feed: ${error instanceof Error ? error.message : String(error)}`);
      setSuccess(''); // Ensure no success message is displayed
      return false;
    } finally {
      setValidatingRss(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (isSubmitting) return;
    
    try {
      setIsSubmitting(true);
      setError('');
      
      // Validate form data
      if (!formData.title.trim()) {
        setError('Feed title is required');
        setIsSubmitting(false);
        return;
      }
      
      if (!formData.url.trim()) {
        setError('Feed URL is required');
        setIsSubmitting(false);
        return;
      }
      
      if (formData.organization_type === 'new' && !formData.organization_name?.trim()) {
        setError('Organization name is required for new organizations');
        setIsSubmitting(false);
        return;
      }
      
      if (formData.organization_type === 'existing' && !formData.organization_id) {
        setError('Please select an existing organization');
        setIsSubmitting(false);
        return;
      }
      
      // Validate the URL is valid RSS feed
      const isValid = await testRssFeed();
      if (!isValid) {
        setIsSubmitting(false);
        return;
      }
      
      let newFeed;
      let organizationName = '';
      
      try {
        // If creating a new organization with a logo
        if (formData.organization_type === 'new' && formData.organization_name) {
          organizationName = formData.organization_name;
          
          // Create organization with logo if available
          if (formData.organization_logo) {
            // Create FormData for the organization with logo
            const orgFormData = new FormData();
            orgFormData.append('name', formData.organization_name);
            
            if (formData.organization_logo) {
              orgFormData.append('logo', formData.organization_logo);
            }
            
            // Create the organization first
            const newOrg = await apiService.createOrganizationWithLogo(orgFormData);
            
            // Then create the feed with the new organization ID
            const feedData: FeedCreateParams = {
              title: formData.title,
              url: formData.url,
              description: formData.description || '',
              organization_type: 'existing',
              organization_id: newOrg.id
            };
            
            newFeed = await apiService.createFeed(feedData);
          } else {
            // No logo, use regular feed creation
            const feedData: FeedCreateParams = {
              title: formData.title,
              url: formData.url,
              description: formData.description || '',
              organization_type: 'new',
              organization_name: formData.organization_name
            };
            
            newFeed = await apiService.createFeed(feedData);
          }
        } else {
          // Using existing organization
          const feedData: FeedCreateParams = {
            title: formData.title,
            url: formData.url,
            description: formData.description || '',
            organization_type: 'existing',
            organization_id: formData.organization_id
          };
          
          // Get organization name for success message
          const org = organizations.find(o => o.id.toString() === formData.organization_id?.toString());
          if (org) {
            organizationName = org.name;
          }
          
          newFeed = await apiService.createFeed(feedData);
        }
        
        console.log('Feed created successfully:', newFeed);
        
        // Reset form and show success state
        setAddedFeedDetails({
          title: formData.title,
          url: formData.url,
          organizationName
        });
        
        setShowSuccessModal(true);
        resetForm();
      } catch (error) {
        console.error('Error creating feed:', error);
        if (error instanceof Error) {
          setError(`Failed to create feed: ${error.message}`);
        } else {
          setError('Failed to create feed due to an unknown error');
        }
      }
    } catch (error) {
      console.error('Form submission error:', error);
      if (error instanceof Error) {
        setError(`Error: ${error.message}`);
      } else {
        setError('An unknown error occurred');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const resetForm = () => {
    setFormData({
      title: '',
      url: '',
      description: '',
      organization_type: 'new',
      organization_id: '',
      organization_name: '',
      organization_logo: null
    });
    setLogoPreview(null);
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="flex items-center space-x-2">
          <svg className="animate-spin h-5 w-5 text-blue-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <p className="text-blue-600 font-medium">Loading...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto bg-white rounded-xl shadow-md p-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Add RSS Feed</h1>
        <p className="text-gray-600 mb-8">Add a new RSS feed to the aggregator</p>
        
        {success && (
          <div className="mb-6 p-4 bg-green-50 border border-green-200 text-green-700 rounded-lg flex items-start">
            <svg className="h-5 w-5 mr-2 mt-0.5 flex-shrink-0" viewBox="0 0 20 20" fill="currentColor">
              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
            </svg>
            <span>{success}</span>
          </div>
        )}
        
        <form onSubmit={handleSubmit} className="space-y-8">
          <div className="bg-gray-50 p-6 rounded-lg border border-gray-200">
            <h2 className="text-xl font-semibold text-gray-900 mb-4">Feed Information</h2>
            <div className="space-y-5">
              <div>
                <label htmlFor="title" className="block text-sm font-medium text-gray-700 mb-1">
                  Feed Title <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  id="title"
                  name="title"
                  value={formData.title}
                  onChange={handleChange}
                  className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-800 p-3"
                  required
                />
                <p className="mt-1 text-sm text-blue-600">The name of the RSS feed as it will appear in the aggregator</p>
              </div>
              
              <div>
                <label htmlFor="url" className="block text-sm font-medium text-gray-700 mb-1">
                  Feed URL <span className="text-red-500">*</span>
                </label>
                <div className="flex space-x-2">
                  <input
                    type="url"
                    id="url"
                    name="url"
                    value={formData.url}
                    onChange={handleChange}
                    placeholder="https://example.com/feed.xml"
                    className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-800 p-3"
                    required
                  />
                  <button
                    type="button"
                    onClick={testRssFeed}
                    disabled={validatingRss}
                    className="px-3 py-1.5 bg-gray-200 text-gray-700 text-sm rounded hover:bg-gray-300 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    {validatingRss ? 'Validating...' : 'Validate RSS'}
                  </button>
                </div>
                <p className="mt-1 text-sm text-blue-600">Enter the full RSS feed URL including http:// or https://</p>
                <p className="mt-1 text-xs text-gray-500">Click "Validate RSS" to check if the URL is a valid RSS feed before submitting.</p>
              </div>
              
              <div>
                <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
                  Description
                </label>
                <textarea
                  id="description"
                  name="description"
                  value={formData.description}
                  onChange={handleChange}
                  rows={3}
                  className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-800 p-3"
                />
                <p className="mt-1 text-sm text-blue-600">Optional description of the feed's content</p>
              </div>
            </div>
          </div>
          
          <div className="bg-gray-50 p-6 rounded-lg border border-gray-200">
            <h2 className="text-xl font-semibold text-gray-900 mb-4">Organization Information</h2>
            <div className="space-y-5">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Organization Type <span className="text-red-500">*</span>
                </label>
                <div className="space-x-6 flex items-center">
                  <div className="flex items-center">
                    <input
                      type="radio"
                      id="organization_type_new"
                      name="organization_type"
                      value="new"
                      checked={formData.organization_type === 'new'}
                      onChange={handleChange}
                      className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300"
                    />
                    <label htmlFor="organization_type_new" className="ml-2 block text-sm text-gray-700">
                      New Organization
                    </label>
                  </div>
                  
                  <div className="flex items-center">
                    <input
                      type="radio"
                      id="organization_type_existing"
                      name="organization_type"
                      value="existing"
                      checked={formData.organization_type === 'existing'}
                      onChange={handleChange}
                      className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300"
                    />
                    <label htmlFor="organization_type_existing" className="ml-2 block text-sm text-gray-700">
                      Existing Organization
                    </label>
                  </div>
                </div>
              </div>
              
              {formData.organization_type === 'new' ? (
                <div className="space-y-5">
                  <div>
                    <label htmlFor="organization_name" className="block text-sm font-medium text-gray-700 mb-1">
                      Organization Name <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      id="organization_name"
                      name="organization_name"
                      value={formData.organization_name}
                      onChange={handleChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-800 p-3"
                      required={formData.organization_type === 'new'}
                    />
                    <p className="mt-1 text-sm text-blue-600">The name of the publishing organization</p>
                  </div>
                  
                  <div>
                    <label htmlFor="organization_logo" className="block text-sm font-medium text-gray-700 mb-1">
                      Organization Logo
                    </label>
                    <div className="mt-1 flex items-center space-x-4">
                      <div 
                        className="flex items-center justify-center w-24 h-24 border-2 border-dashed border-gray-300 rounded-lg overflow-hidden bg-gray-100"
                      >
                        {logoPreview ? (
                          <img 
                            src={logoPreview} 
                            alt="Organization logo preview" 
                            className="w-full h-full object-contain"
                          />
                        ) : (
                          <svg className="h-8 w-8 text-gray-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                          </svg>
                        )}
                      </div>
                      <div className="flex flex-col">
                        <input
                          type="file"
                          id="organization_logo"
                          name="organization_logo"
                          ref={fileInputRef}
                          onChange={handleFileChange}
                          accept="image/*"
                          className="hidden"
                        />
                        <div className="flex space-x-2">
                          <button
                            type="button"
                            onClick={() => fileInputRef.current?.click()}
                            className="px-3 py-1.5 bg-gray-200 text-gray-700 text-sm rounded hover:bg-gray-300 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                          >
                            {logoPreview ? 'Change' : 'Upload'} Logo
                          </button>
                          {logoPreview && (
                            <button
                              type="button"
                              onClick={handleRemoveLogo}
                              className="px-3 py-1.5 bg-red-100 text-red-700 text-sm rounded hover:bg-red-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
                            >
                              Remove
                            </button>
                          )}
                        </div>
                        <p className="mt-1 text-sm text-blue-600">Optional. Recommended size: 128x128px</p>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div>
                  <label htmlFor="organization_id" className="block text-sm font-medium text-gray-700 mb-1">
                    Select Organization <span className="text-red-500">*</span>
                  </label>
                  <select
                    id="organization_id"
                    name="organization_id"
                    value={formData.organization_id}
                    onChange={handleChange}
                    className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-800 p-3"
                    required={formData.organization_type === 'existing'}
                  >
                    <option value="">Select an organization</option>
                    {organizations.map(org => (
                      <option key={org.id} value={org.id.toString()}>
                        {org.name}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1 text-sm text-blue-600">Choose an existing organization from the list</p>
                </div>
              )}
            </div>
          </div>
          
          <div className="flex flex-col space-y-4">
            {error && (
              <div className="p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg flex items-start">
                <svg className="h-5 w-5 mr-2 mt-0.5 flex-shrink-0" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
                <span>{error}</span>
              </div>
            )}
          
            <div className="flex justify-end space-x-3">
              <button
                type="button"
                onClick={() => router.push('/dashboard')}
                className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                Cancel
              </button>
            
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
              >
                {isSubmitting ? (
                  <>
                    <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    Adding...
                  </>
                ) : 'Add Feed'}
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Success Modal */}
      {showSuccessModal && (
        <div className={`fixed inset-0 backdrop-blur-sm bg-white/10 flex items-center justify-center z-50 p-4 transition-opacity duration-300 ${isClosingModal ? 'opacity-0' : 'opacity-100'}`}>
          <div className={`bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden transition-transform duration-300 ${isClosingModal ? 'scale-95 opacity-0' : 'scale-100 opacity-100'} ${!isClosingModal ? 'animate-fadeIn' : ''}`}>
            <div className="p-6">
              <div className="flex justify-center mb-4">
                <div className="h-16 w-16 bg-green-100 rounded-full flex items-center justify-center">
                  <svg className="h-10 w-10 text-green-600 animate-bounceIn" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                </div>
              </div>
              <h3 className="text-xl font-bold text-center text-gray-900 mb-2">Feed Added Successfully!</h3>
              <div className="bg-gray-50 p-4 rounded-md mb-4">
                <div className="mb-2">
                  <span className="text-sm font-medium text-gray-500">Feed Title:</span>
                  <p className="text-gray-900">{addedFeedDetails?.title}</p>
                </div>
                <div className="mb-2">
                  <span className="text-sm font-medium text-gray-500">URL:</span>
                  <p className="text-gray-900 break-all">{addedFeedDetails?.url}</p>
                </div>
                <div>
                  <span className="text-sm font-medium text-gray-500">Organization:</span>
                  <p className="text-gray-900">{addedFeedDetails?.organizationName}</p>
                </div>
              </div>
              <div className="flex justify-center">
                <button
                  onClick={() => {
                    setIsClosingModal(true);
                    setTimeout(() => {
                      setShowSuccessModal(false);
                      setIsClosingModal(false);
                    }, 300);
                  }}
                  className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
} 