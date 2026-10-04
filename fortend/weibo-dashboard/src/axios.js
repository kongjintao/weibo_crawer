import axios from 'axios'

const instance = axios.create({
  baseURL: process.env.VUE_APP_API_BASE || 'http://127.0.0.1:5000',
  withCredentials: true
})

export default instance
