import React from 'react';
import { Routes, Route } from 'react-router-dom';
import { HomePage } from './pages/HomePage';
import { BrowserPage } from './pages/BrowserPage';
import { ComparisonPage } from './pages/ComparisonPage';
import { AnalysisPage } from './pages/AnalysisPage';
import { DataPage } from './pages/DataPage';

const App: React.FC = () => {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/browser" element={<BrowserPage />} />
      <Route path="/browser/:sampleId" element={<BrowserPage />} />
      <Route path="/browser/compare" element={<ComparisonPage />} />
      <Route path="/analysis" element={<AnalysisPage />} />
      <Route path="/analysis/ld" element={<AnalysisPage />} />
      <Route path="/analysis/pathway" element={<AnalysisPage />} />
      <Route path="/analysis/phenotype" element={<AnalysisPage />} />
      <Route path="/analysis/3d" element={<AnalysisPage />} />
      <Route path="/data" element={<DataPage />} />
    </Routes>
  );
};

export default App;
