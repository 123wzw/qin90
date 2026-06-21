import React, { useState } from 'react';
import { Link } from 'react-router-dom';

export const HomePage: React.FC = () => {
  const [hoveredFeature, setHoveredFeature] = useState<string | null>(null);

  const features = [
    {
      id: 'browser',
      title: 'Genome Browser',
      description: 'Interactive genome browser with multi-scale visualization from whole genome to single base resolution.',
      icon: '🧬',
      link: '/browser',
      color: 'from-cyan-500 to-blue-600',
    },
    {
      id: 'comparison',
      title: 'Sample Comparison',
      description: 'Compare two samples side-by-side with mirror view and somatic mutation detection.',
      icon: '🔬',
      link: '/browser/compare',
      color: 'from-orange-500 to-red-600',
    },
    {
      id: 'analysis',
      title: 'Association Analysis',
      description: 'LD analysis, pathway enrichment, and phenotype association with interactive visualizations.',
      icon: '📊',
      link: '/analysis',
      color: 'from-purple-500 to-pink-600',
    },
    {
      id: 'data',
      title: 'Data Management',
      description: 'Upload and manage VCF files with real-time parsing progress tracking.',
      icon: '💾',
      link: '/data',
      color: 'from-green-500 to-teal-600',
    },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-deep-space via-deep-sea to-deep-space">
      <div className="absolute inset-0 overflow-hidden">
        <div className="absolute top-20 left-20 w-96 h-96 bg-cyber-teal opacity-5 rounded-full blur-3xl"></div>
        <div className="absolute bottom-20 right-20 w-96 h-96 bg-molecule-orange opacity-5 rounded-full blur-3xl"></div>
      </div>

      <header className="relative z-10 p-6">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyber-teal to-deep-sea flex items-center justify-center text-xl">
              🧬
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">GenomeViz</h1>
              <p className="text-xs text-gray-400">Variant Visualization Platform</p>
            </div>
          </div>
          <nav className="flex items-center gap-6">
            <Link to="/browser" className="text-sm text-gray-300 hover:text-white transition-colors">
              Browser
            </Link>
            <Link to="/analysis" className="text-sm text-gray-300 hover:text-white transition-colors">
              Analysis
            </Link>
            <Link to="/data" className="text-sm text-gray-300 hover:text-white transition-colors">
              Data
            </Link>
          </nav>
        </div>
      </header>

      <main className="relative z-10 max-w-7xl mx-auto px-6 py-12">
        <div className="text-center mb-16">
          <h2 className="text-5xl font-bold text-white mb-6">
            Visualize Genome Variants
            <br />
            <span className="bg-gradient-to-r from-cyber-teal to-molecule-orange bg-clip-text text-transparent">
              At Scale
            </span>
          </h2>
          <p className="text-xl text-gray-400 max-w-2xl mx-auto mb-8">
            Interactive platform for exploring millions of genomic variants with 
            real-time analysis and publication-ready visualizations.
          </p>
          <div className="flex items-center justify-center gap-4">
            <Link to="/browser" className="btn-primary px-8 py-3 text-lg">
              Launch Browser
            </Link>
            <Link to="/data" className="btn-secondary px-8 py-3 text-lg">
              Upload Data
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-16">
          {features.map((feature) => (
            <Link
              key={feature.id}
              to={feature.link}
              className="group relative overflow-hidden rounded-2xl p-6 bg-deep-space bg-opacity-80 border border-deep-sea hover:border-cyber-teal transition-all duration-300 hover:transform hover:-translate-y-1"
              onMouseEnter={() => setHoveredFeature(feature.id)}
              onMouseLeave={() => setHoveredFeature(null)}
            >
              <div className={`absolute inset-0 bg-gradient-to-br ${feature.color} opacity-0 group-hover:opacity-10 transition-opacity duration-300`}></div>
              <div className="relative z-10">
                <div className="text-4xl mb-4">{feature.icon}</div>
                <h3 className="text-lg font-semibold text-white mb-2">{feature.title}</h3>
                <p className="text-sm text-gray-400">{feature.description}</p>
                <div className={`mt-4 text-sm text-cyber-teal flex items-center gap-1 transform transition-transform duration-300 ${hoveredFeature === feature.id ? 'translate-x-2' : ''}`}>
                  Explore →
                </div>
              </div>
            </Link>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 p-8 bg-deep-space bg-opacity-60 rounded-3xl border border-deep-sea">
          <div className="text-center">
            <div className="text-4xl font-bold text-cyber-teal mb-2">5M+</div>
            <div className="text-sm text-gray-400">Variants per Sample</div>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold text-molecule-orange mb-2">60fps</div>
            <div className="text-sm text-gray-400">Interactive Performance</div>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold text-purple-400 mb-2">3Gb</div>
            <div className="text-sm text-gray-400">Human Genome Size</div>
          </div>
        </div>
      </main>

      <footer className="relative z-10 border-t border-deep-sea mt-16">
        <div className="max-w-7xl mx-auto px-6 py-8 flex items-center justify-between">
          <p className="text-sm text-gray-500">© 2024 GenomeViz Platform</p>
          <div className="flex items-center gap-6 text-sm text-gray-500">
            <span>Powered by D3.js + Deck.gl</span>
            <span>FastAPI + ClickHouse</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
