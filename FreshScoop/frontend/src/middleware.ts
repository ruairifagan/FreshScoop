import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

// Add paths that don't require authentication
const publicPaths = ['/auth/login', '/auth/register', '/'];

// Add API paths that should be accessible without authentication
const publicApiPaths = [
  '/api/auth/login',
  '/api/auth/register'
];

export function middleware(request: NextRequest) {
  const token = request.cookies.get('token');
  const { pathname } = request.nextUrl;

  // Check if the request is for a static file
  if (pathname.match(/\.(png|jpg|jpeg|svg|gif|ico|css|js)$/)) {
    return NextResponse.next();
  }

  // Always allow API requests to pass through - they'll be authenticated by the backend
  if (pathname.startsWith('/api/')) {
    return NextResponse.next();
  }

  // Allow access to public paths
  if (publicPaths.includes(pathname)) {
    return NextResponse.next();
  }

  // Redirect to home if no token is present
  if (!token) {
    const url = new URL('/', request.url);
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

// Configure which routes to run middleware on
export const config = {
  matcher: [
    /*
     * Match all request paths except for the ones starting with:
     * - api (API routes)
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     */
    '/((?!_next/static|_next/image|favicon.ico).*)',
  ],
}; 