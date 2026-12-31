// Mirrors CATEGORIES in tandao_file_agent.py and CATEGORY_COLORS in ui_theme.py.
export const CATEGORIES = [
  { name: 'Documents', color: '#2F5D8C', icon: 'file-text', ext: 'PDF', count: 9 },
  { name: 'Spreadsheets', color: '#4B6B1F', icon: 'table-2', ext: 'XLSX', count: 6 },
  { name: 'Presentations', color: '#A8441B', icon: 'presentation', ext: 'PPTX', count: 5 },
  { name: 'Images', color: '#7A3E86', icon: 'image', ext: 'JPG', count: 8 },
  { name: '3D models', color: '#4A4FA3', icon: 'box', ext: 'GLB', count: 8 },
  { name: 'Video', color: '#A02C4A', icon: 'film', ext: 'MP4', count: 4 },
  { name: 'Audio', color: '#0E6B78', icon: 'music', ext: 'MP3', count: 4 },
  { name: 'Archives', color: '#6B5433', icon: 'archive', ext: 'ZIP', count: 5 },
  { name: 'Code', color: '#3D4457', icon: 'code', ext: 'PY', count: 5 },
];
export const TOTAL = CATEGORIES.reduce((sum, c) => sum + c.count, 0);
