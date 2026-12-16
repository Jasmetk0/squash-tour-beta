import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import React from 'react'
import ReactDOM from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router-dom'

import App from './App'
import { NativeForkTour } from './pages/gen2/NativeForkTour'
import { nativeForkPage } from './pages/gen2/nativeForkApi'
import './styles.css'

const client = new QueryClient()
const nativeFork = window.location.pathname === nativeForkPage
const router = nativeFork ? null : createBrowserRouter([{ path: '*', element: <App /> }])

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={client}>
      {router ? <RouterProvider router={router} /> : <NativeForkTour />}
    </QueryClientProvider>
  </React.StrictMode>
)
