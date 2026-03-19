import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'

// Mock the API module used by the hook
jest.mock('../../services/api', () => ({
  askQuestion: jest.fn(),
}))

import { askQuestion } from '../../services/api'
import Chat from '../Chat'

describe('Chat component', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  test('renders input textarea', () => {
    render(<Chat />)
    const textarea = screen.getByLabelText(/Question/i)
    expect(textarea).toBeInTheDocument()
  })

  test('sends a message and displays response', async () => {
    const user = userEvent.setup()
    // simulate a short network delay
    askQuestion.mockImplementation(() => new Promise((res) => setTimeout(() => res({ answer: 'Hello from bot', sources: [] }), 50)))

    render(<Chat />)

    const textarea = screen.getByLabelText(/Question/i)
    const button = screen.getByRole('button', { name: /send/i })

    // type and submit
    await user.type(textarea, 'What is the status?')
    expect(button).toBeEnabled()
    await user.click(button)

    // input should be disabled while loading
    expect(textarea).toBeDisabled()
    expect(button).toBeDisabled()

    // bot response appears
    const botMessage = await screen.findByText(/Hello from bot/i)
    expect(botMessage).toBeInTheDocument()

    // after response input should be enabled
    await waitFor(() => expect(textarea).toBeEnabled())
  })
})
