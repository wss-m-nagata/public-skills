<script setup lang="ts">
const { message, kind, visible, notificationId } = useNotify()
</script>

<template>
  <v-app>
    <v-main>
      <NuxtPage />
    </v-main>
    <AppFeedbackNotification
      :key="notificationId"
      v-model:visible="visible"
      :message="message"
      :kind="kind"
    />
  </v-app>
</template>

<style>
:root {
  --app-content-padding-inline: 20px;
}
</style>
