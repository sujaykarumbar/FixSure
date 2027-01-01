self.addEventListener('push', (event) => {
  const data = event.data?.json() || {}
  event.waitUntil(
    self.registration.showNotification('FixSure · ' + (data.title || 'New update'), {
      body: 'Open FixSure to see your private update.',
      tag: data.id,
      icon: '/icon.svg',
    }),
  )
})
self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  event.waitUntil(self.clients.openWindow('/desk/notifications'))
})
