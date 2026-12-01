import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout } from '@/components/layout/Layout'
import { CursoPage } from '@/pages/CursoPage'
import { EstudiantePage } from '@/pages/EstudiantePage'
import { ExpedientePage } from '@/pages/ExpedientePage'
import { InicioPage } from '@/pages/InicioPage'
import { MatriculaPage } from '@/pages/MatriculaPage'
import { NotaPage } from '@/pages/NotaPage'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<InicioPage />} />
          <Route path="estudiantes" element={<EstudiantePage />} />
          <Route path="cursos" element={<CursoPage />} />
          <Route path="matricula" element={<MatriculaPage />} />
          <Route path="notas" element={<NotaPage />} />
          <Route path="expediente" element={<ExpedientePage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
