// Names mirror CATEGORIES in tandao_file_agent.py and `color` mirrors CATEGORY_COLORS in ui_theme.py.
// `pop` is the brighter toy version used in the 3D scene.
export const CATEGORIES = [
  { name: 'Documents', pop: '#2F7BFF', color: '#2F5D8C', icon: 'file-text', ext: 'PDF', count: 9 },
  { name: 'Spreadsheets', pop: '#43A81C', color: '#4B6B1F', icon: 'table-2', ext: 'XLSX', count: 6 },
  { name: 'Presentations', pop: '#FF6B1A', color: '#A8441B', icon: 'presentation', ext: 'PPTX', count: 5 },
  { name: 'Images', pop: '#A24BFF', color: '#7A3E86', icon: 'image', ext: 'JPG', count: 8 },
  { name: '3D models', pop: '#5458F5', color: '#4A4FA3', icon: 'box', ext: 'GLB', count: 8 },
  { name: 'Video', pop: '#F5325F', color: '#A02C4A', icon: 'film', ext: 'MP4', count: 4 },
  { name: 'Audio', pop: '#00A3B5', color: '#0E6B78', icon: 'music', ext: 'MP3', count: 4 },
  { name: 'Archives', pop: '#E09A12', color: '#6B5433', icon: 'archive', ext: 'ZIP', count: 5 },
  { name: 'Code', pop: '#46536F', color: '#3D4457', icon: 'code', ext: 'PY', count: 5 },
];
export const TOTAL = CATEGORIES.reduce((sum, c) => sum + c.count, 0);
