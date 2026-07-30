import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';
import { AlarmsScreen } from '../screens/AlarmsScreen';
import { CalendarScreen } from '../screens/CalendarScreen';
import { HomeScreen } from '../screens/HomeScreen';
import { NotesScreen } from '../screens/NotesScreen';
import { RemindersScreen } from '../screens/RemindersScreen';
import { ShoppingListScreen } from '../screens/ShoppingListScreen';
import { TodosScreen } from '../screens/TodosScreen';
import { RootStackParamList } from './types';

const Stack = createNativeStackNavigator<RootStackParamList>();

export function RootNavigator() {
  return (
    <NavigationContainer>
      <Stack.Navigator initialRouteName="Home">
        <Stack.Screen name="Home" component={HomeScreen} options={{ title: 'Digital Chintu' }} />
        <Stack.Screen name="Reminders" component={RemindersScreen} />
        <Stack.Screen name="Alarms" component={AlarmsScreen} />
        <Stack.Screen name="Todos" component={TodosScreen} />
        <Stack.Screen
          name="ShoppingList"
          component={ShoppingListScreen}
          options={{ title: 'Shopping List' }}
        />
        <Stack.Screen name="Notes" component={NotesScreen} />
        <Stack.Screen name="Calendar" component={CalendarScreen} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
