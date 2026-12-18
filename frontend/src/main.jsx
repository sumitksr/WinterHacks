import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import Finder from './Finder.jsx'

const finderId = new URLSearchParams(window.location.search).get('find')

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {finderId ? <Finder finderId={finderId} /> : <App />}
  </StrictMode>,
)
